"""
Workflow data access repository
"""
from sqlalchemy import func, and_, or_, desc
from app import db
from app.models.models import (
    WorkflowConfiguration, WorkflowStep, WorkflowStepUser, 
    Deferal, ApprovalHistory, User
)
from app.models.enums import DeferalStatus, ApprovalAction
from .base_repository import BaseRepository

class WorkflowRepository(BaseRepository):
    def __init__(self):
        super().__init__(WorkflowConfiguration)
    
    def get_pending_approvals_for_user(self, user_id, branch_code=None):
        """Get deferrals pending approval by user"""
        # Get steps where user is assigned
        user_steps = db.session.query(WorkflowStepUser.step_id).filter_by(user_id=user_id).subquery()
        
        query = Deferal.query.filter(
            and_(
                Deferal.status == DeferalStatus.PENDING_APPROVAL,
                Deferal.current_step_id.in_(user_steps)
            )
        )
        
        # Apply branch filter for non-admin users
        user = User.query.get(user_id)
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if branch_code:
                query = query.filter(Deferal.branch_code == branch_code)
        
        return query.order_by(desc(Deferal.created_at)).all()
    
    def get_workflow_statistics(self):
        """Get workflow performance statistics"""
        # Average approval time by workflow
        avg_approval_times = db.session.query(
            WorkflowConfiguration.name,
            func.avg(
                func.julianday(Deferal.updated_at) - func.julianday(Deferal.created_at)
            ).label('avg_days')
        ).join(
            Deferal, Deferal.workflow_id == WorkflowConfiguration.id
        ).filter(
            Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.REGULARIZED])
        ).group_by(WorkflowConfiguration.id, WorkflowConfiguration.name).all()
        
        # Step-wise bottlenecks
        step_bottlenecks = db.session.query(
            WorkflowStep.id,
            WorkflowStepType.name,
            func.count(Deferal.id).label('pending_count'),
            func.avg(Deferal.aging_days).label('avg_aging')
        ).join(
            Deferal, Deferal.current_step_id == WorkflowStep.id
        ).join(
            WorkflowStepType, WorkflowStep.step_type == WorkflowStepType.id
        ).filter(
            Deferal.status == DeferalStatus.PENDING_APPROVAL
        ).group_by(
            WorkflowStep.id, WorkflowStepType.name
        ).order_by(desc('pending_count')).all()
        
        # Approval success rates
        approval_rates = db.session.query(
            WorkflowStepType.name,
            func.count(ApprovalHistory.id).label('total_approvals'),
            func.sum(
                func.case(
                    (ApprovalHistory.action == ApprovalAction.APPROVE, 1),
                    else_=0
                )
            ).label('approved_count')
        ).join(
            WorkflowStep, ApprovalHistory.step_id == WorkflowStep.id
        ).join(
            WorkflowStepType, WorkflowStep.step_type == WorkflowStepType.id
        ).group_by(WorkflowStepType.name).all()
        
        return {
            'avg_approval_times': [
                {
                    'workflow': result.name,
                    'avg_days': round(result.avg_days or 0, 2)
                }
                for result in avg_approval_times
            ],
            'step_bottlenecks': [
                {
                    'step_type': result.name,
                    'pending_count': result.pending_count,
                    'avg_aging': round(result.avg_aging or 0, 1)
                }
                for result in step_bottlenecks
            ],
            'approval_rates': [
                {
                    'step_type': result.name,
                    'total_approvals': result.total_approvals,
                    'success_rate': round(
                        (result.approved_count / result.total_approvals * 100) 
                        if result.total_approvals > 0 else 0, 2
                    )
                }
                for result in approval_rates
            ]
        }
    
    def get_user_approval_statistics(self, user_id):
        """Get approval statistics for a specific user"""
        total_approvals = ApprovalHistory.query.filter_by(approver_id=user_id).count()
        
        approved_count = ApprovalHistory.query.filter_by(
            approver_id=user_id,
            action=ApprovalAction.APPROVE
        ).count()
        
        rejected_count = ApprovalHistory.query.filter_by(
            approver_id=user_id,
            action=ApprovalAction.REJECT
        ).count()
        
        modification_requests = ApprovalHistory.query.filter_by(
            approver_id=user_id,
            action=ApprovalAction.REQUEST_MODIFICATION
        ).count()
        
        # Average response time (in days)
        avg_response_time = db.session.query(
            func.avg(
                func.julianday(ApprovalHistory.created_at) - 
                func.julianday(Deferal.created_at)
            )
        ).join(
            Deferal, ApprovalHistory.deferal_id == Deferal.id
        ).filter(
            ApprovalHistory.approver_id == user_id
        ).scalar()
        
        return {
            'total_approvals': total_approvals,
            'approved_count': approved_count,
            'rejected_count': rejected_count,
            'modification_requests': modification_requests,
            'avg_response_days': round(avg_response_time or 0, 2),
            'approval_rate': round(
                (approved_count / total_approvals * 100) if total_approvals > 0 else 0, 2
            )
        }
    
    def get_workflow_by_type(self, deferal_type_id):
        """Get active workflow for deferral type"""
        return WorkflowConfiguration.query.filter_by(
            deferal_type=deferal_type_id,
            is_active=True
        ).first()
    
    def get_next_step_in_workflow(self, workflow_id, current_step_order):
        """Get next step in workflow sequence"""
        return WorkflowStep.query.filter(
            and_(
                WorkflowStep.workflow_id == workflow_id,
                WorkflowStep.step_order > current_step_order,
                WorkflowStep.is_active == True
            )
        ).order_by(WorkflowStep.step_order).first()
    
    def get_step_users(self, step_id):
        """Get users assigned to a workflow step"""
        return db.session.query(
            WorkflowStepUser,
            User
        ).outerjoin(
            User, WorkflowStepUser.user_id == User.id
        ).filter(
            WorkflowStepUser.step_id == step_id
        ).all()
    
    def is_user_assigned_to_step(self, step_id, user_id):
        """Check if user is assigned to workflow step"""
        return WorkflowStepUser.query.filter_by(
            step_id=step_id,
            user_id=user_id
        ).first() is not None
    
    def get_workflow_performance_metrics(self, workflow_id):
        """Get performance metrics for specific workflow"""
        # Total deferrals processed
        total_deferrals = Deferal.query.filter_by(workflow_id=workflow_id).count()
        
        # Completed deferrals
        completed_deferrals = Deferal.query.filter(
            and_(
                Deferal.workflow_id == workflow_id,
                Deferal.status.in_([DeferalStatus.REGULARIZED, DeferalStatus.ACTIVE])
            )
        ).count()
        
        # Average processing time
        avg_processing_time = db.session.query(
            func.avg(
                func.julianday(Deferal.updated_at) - func.julianday(Deferal.created_at)
            )
        ).filter(
            and_(
                Deferal.workflow_id == workflow_id,
                Deferal.status.in_([DeferalStatus.REGULARIZED, DeferalStatus.ACTIVE])
            )
        ).scalar()
        
        # Step-wise metrics
        step_metrics = db.session.query(
            WorkflowStep.step_order,
            WorkflowStepType.name.label('step_name'),
            func.count(ApprovalHistory.id).label('total_actions'),
            func.avg(
                func.case(
                    (ApprovalHistory.action == ApprovalAction.APPROVE, 1),
                    else_=0
                )
            ).label('approval_rate')
        ).join(
            WorkflowStepType, WorkflowStep.step_type == WorkflowStepType.id
        ).outerjoin(
            ApprovalHistory, ApprovalHistory.step_id == WorkflowStep.id
        ).filter(
            WorkflowStep.workflow_id == workflow_id
        ).group_by(
            WorkflowStep.id, WorkflowStep.step_order, WorkflowStepType.name
        ).order_by(WorkflowStep.step_order).all()
        
        return {
            'total_deferrals': total_deferrals,
            'completed_deferrals': completed_deferrals,
            'completion_rate': round(
                (completed_deferrals / total_deferrals * 100) if total_deferrals > 0 else 0, 2
            ),
            'avg_processing_days': round(avg_processing_time or 0, 2),
            'step_metrics': [
                {
                    'step_order': metric.step_order,
                    'step_name': metric.step_name,
                    'total_actions': metric.total_actions,
                    'approval_rate': round((metric.approval_rate or 0) * 100, 2)
                }
                for metric in step_metrics
            ]
        }
