"""
Workflow management service for approval processes
"""
from datetime import datetime
from app import db
from app.models.models import (
    WorkflowConfiguration, WorkflowStep, WorkflowStepType, WorkflowStepUser,
    Deferal, ApprovalHistory, AuditLog, User
)
from app.models.enums import ApprovalAction, DeferalStatus
from app.repositories.workflow_repository import WorkflowRepository
import json

class WorkflowService:
    def __init__(self):
        self.repository = WorkflowRepository()
    
    def get_workflow_status(self, deferral_id):
        """Get complete workflow status for a deferral"""
        deferral = Deferal.query.get(deferral_id)
        if not deferral or not deferral.workflow_id:
            return None
        
        workflow = WorkflowConfiguration.query.get(deferral.workflow_id)
        if not workflow:
            return None
        
        # Get all steps with their status
        steps = []
        for step in sorted(workflow.steps, key=lambda x: x.step_order):
            step_info = {
                'id': step.id,
                'order': step.step_order,
                'type': step.step_type_ref.name if step.step_type_ref else 'Unknown',
                'is_current': step.id == deferral.current_step_id,
                'is_completed': False,
                'approver': None,
                'approved_at': None,
                'comments': None,
                'users': []
            }
            
            # Get step users
            for step_user in step.users:
                user = User.query.get(step_user.user_id)
                step_info['users'].append({
                    'user_id': step_user.user_id,
                    'name': user.full_name if user else step_user.user_name,
                    'employee_id': user.employee_id if user else step_user.employee_id
                })
            
            # Check if step is completed
            approval = ApprovalHistory.query.filter_by(
                deferal_id=deferral_id,
                step_id=step.id
            ).order_by(ApprovalHistory.created_at.desc()).first()
            
            if approval:
                step_info['is_completed'] = approval.action == ApprovalAction.APPROVE
                step_info['approver'] = approval.approver_name
                step_info['approved_at'] = approval.created_at
                step_info['comments'] = approval.comments
            
            steps.append(step_info)
        
        return {
            'workflow': {
                'id': workflow.id,
                'name': workflow.name,
                'description': workflow.description
            },
            'steps': steps,
            'current_step_id': deferral.current_step_id,
            'status': deferral.status.value
        }
    
    def can_user_approve_step(self, step_id, user_id):
        """Check if user can approve the given step"""
        if not step_id:
            return False
        
        # Check if user is assigned to this step
        step_user = WorkflowStepUser.query.filter_by(
            step_id=step_id,
            user_id=user_id
        ).first()
        
        if step_user:
            return True
        
        # Check if user role matches step type requirements
        step = WorkflowStep.query.get(step_id)
        user = User.query.get(user_id)
        
        if step and user and step.step_type_ref:
            step_type_name = step.step_type_ref.name
            user_role = user.role
            
            # Role-based approval logic
            role_mappings = {
                'CS': ['Customer Service'],
                'BM': ['Branch Manager'],
                'BOM': ['Branch Operations Manager'],
                'LSC': ['Liability Service Center'],
                'CSOM': ['Central Service Operations Manager'],
                'CMO': ['Central Operations'],
                'MBU': ['Merchant Business Unit'],
                'FRM': ['Financial Risk Management'],
                'ADMIN': ['System Administrator']
            }
            
            allowed_steps = role_mappings.get(user_role, [])
            return step_type_name in allowed_steps
        
        return False
    
    def process_approval(self, deferral_id, user_id, action, comments=''):
        """Process approval/rejection for a deferral"""
        try:
            deferral = Deferal.query.get(deferral_id)
            if not deferral:
                raise ValueError('Deferral not found')
            
            if not deferral.current_step_id:
                raise ValueError('No active step to approve')
            
            # Check if user can approve this step
            if not self.can_user_approve_step(deferral.current_step_id, user_id):
                raise ValueError('User not authorized to approve this step')
            
            # Validate action
            try:
                approval_action = ApprovalAction(action)
            except ValueError:
                raise ValueError('Invalid approval action')
            
            user = User.query.get(user_id)
            
            # Create approval history record
            approval = ApprovalHistory(
                deferal_id=deferral_id,
                step_id=deferral.current_step_id,
                approver_id=user_id,
                approver_name=user.full_name if user else '',
                approver_role=user.role if user else '',
                action=approval_action,
                comments=comments
            )
            
            db.session.add(approval)
            
            # Process based on action
            if approval_action == ApprovalAction.APPROVE:
                # Move to next step or complete
                next_step = self._get_next_workflow_step(deferral.workflow_id, deferral.current_step_id)
                
                if next_step:
                    deferral.current_step_id = next_step.id
                    deferral.status = DeferalStatus.PENDING_APPROVAL
                else:
                    # Workflow completed
                    deferral.current_step_id = None
                    deferral.status = DeferalStatus.ACTIVE
                
            elif approval_action == ApprovalAction.REJECT:
                deferral.status = DeferalStatus.RETURNED
                deferral.current_step_id = None
                
            elif approval_action == ApprovalAction.REQUEST_MODIFICATION:
                deferral.status = DeferalStatus.RETURNED
                # Keep current step for resubmission
            
            deferral.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Create audit log
            self._create_audit_log(
                user_id=user_id,
                action=f'APPROVAL_{action.upper()}',
                entity_type='Deferal',
                entity_id=deferral_id,
                details=json.dumps({
                    'step_id': deferral.current_step_id,
                    'comments': comments
                })
            )
            
            return {
                'success': True,
                'message': f'Deferral {action}d successfully',
                'status': deferral.status.value
            }
            
        except Exception as e:
            db.session.rollback()
            raise e
    
    def create_or_update_workflow(self, workflow_data, user_id):
        """Create or update workflow configuration"""
        try:
            if workflow_data.get('id'):
                # Update existing workflow
                workflow = WorkflowConfiguration.query.get(workflow_data['id'])
                if not workflow:
                    raise ValueError('Workflow not found')
                
                workflow.name = workflow_data['name']
                workflow.description = workflow_data.get('description', '')
                workflow.is_active = workflow_data.get('is_active', True)
                
                # Remove existing steps
                for step in workflow.steps:
                    db.session.delete(step)
                
            else:
                # Create new workflow
                workflow = WorkflowConfiguration(
                    deferal_type=workflow_data['deferal_type'],
                    name=workflow_data['name'],
                    description=workflow_data.get('description', ''),
                    is_active=workflow_data.get('is_active', True),
                    created_by_id=user_id
                )
                db.session.add(workflow)
                db.session.flush()  # Get the ID
            
            # Create new steps
            for step_data in workflow_data.get('steps', []):
                step = WorkflowStep(
                    workflow_id=workflow.id,
                    step_type=step_data['step_type'],
                    step_order=step_data['step_order'],
                    is_required=step_data.get('is_required', True)
                )
                db.session.add(step)
                db.session.flush()  # Get the step ID
                
                # Add step users
                for user_data in step_data.get('users', []):
                    if user_data.get('user_id'):  # Only add if user_id is provided
                        step_user = WorkflowStepUser(
                            step_id=step.id,
                            user_id=user_data['user_id'],
                            employee_id=user_data.get('employee_id', ''),
                            user_name=user_data.get('user_name', ''),
                            user_role=user_data.get('user_role', '')
                        )
                        db.session.add(step_user)
            
            db.session.commit()
            
            return {
                'success': True,
                'message': 'Workflow saved successfully',
                'workflow_id': workflow.id
            }
            
        except Exception as e:
            db.session.rollback()
            raise e
    
    def get_all_workflows(self):
        """Get all workflow configurations with steps"""
        workflows = []
        
        for workflow in WorkflowConfiguration.query.all():
            workflow_data = {
                'id': workflow.id,
                'name': workflow.name,
                'description': workflow.description,
                'deferal_type': workflow.deferal_type,
                'is_active': workflow.is_active,
                'created_at': workflow.created_at.isoformat(),
                'steps': []
            }
            
            for step in sorted(workflow.steps, key=lambda x: x.step_order):
                step_data = {
                    'id': step.id,
                    'step_type': step.step_type,
                    'step_order': step.step_order,
                    'is_required': step.is_required,
                    'users': []
                }
                
                for step_user in step.users:
                    user = User.query.get(step_user.user_id)
                    step_data['users'].append({
                        'user_id': step_user.user_id,
                        'employee_id': step_user.employee_id or (user.employee_id if user else ''),
                        'user_name': step_user.user_name or (user.full_name if user else ''),
                        'user_role': step_user.user_role or (user.role if user else '')
                    })
                
                workflow_data['steps'].append(step_data)
            
            workflows.append(workflow_data)
        
        return workflows
    
    def get_user_pending_approvals(self, user_id, branch_code=None):
        """Get deferrals pending approval by user"""
        return self.repository.get_pending_approvals_for_user(user_id, branch_code)
    
    def get_workflow_statistics(self):
        """Get workflow performance statistics"""
        return self.repository.get_workflow_statistics()
    
    # Private helper methods
    def _get_next_workflow_step(self, workflow_id, current_step_id):
        """Get the next step in workflow"""
        current_step = WorkflowStep.query.get(current_step_id)
        if not current_step:
            return None
        
        # Find next step by order
        next_step = WorkflowStep.query.filter(
            WorkflowStep.workflow_id == workflow_id,
            WorkflowStep.step_order > current_step.step_order,
            WorkflowStep.is_active == True
        ).order_by(WorkflowStep.step_order).first()
        
        return next_step
    
    def _create_audit_log(self, user_id, action, entity_type, entity_id, details=None):
        """Create audit log entry"""
        from app.models.models import AuditLog
        
        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details
        )
        db.session.add(audit_log)
