"""
Deferral business logic service
"""
from datetime import datetime, timedelta
from flask import current_app
from app import db
from app.models.models import (
    Deferal, DeferalType, DocumentMaster, DeferralConfig, 
    DeferalAttachment, AuditLog, User, WorkflowConfiguration
)
from app.models.enums import DeferalStatus, PriorityLevel
from app.repositories.deferral_repository import DeferralRepository
import json
import os
import uuid
from werkzeug.utils import secure_filename

class DeferralService:
    def __init__(self):
        self.repository = DeferralRepository()
    
    def create_deferral(self, deferral_data):
        """Create a new deferral with business logic"""
        try:
            # Validate customer deferral limits
            customer_id = deferral_data.get('customer_id')
            if customer_id:
                active_count = self.repository.count_active_deferrals_for_customer(customer_id)
                config = DeferralConfig.query.filter_by(
                    deferal_type=deferral_data['deferal_type']
                ).first()
                
                max_active = config.max_active_deferrals if config else 15
                if active_count >= max_active:
                    raise ValueError(f'Maximum active deferrals ({max_active}) reached for customer')
            
            # Generate unique reference
            ref = self._generate_deferral_reference()
            
            # Get workflow configuration
            workflow = WorkflowConfiguration.query.filter_by(
                deferal_type=deferral_data['deferal_type'],
                is_active=True
            ).first()
            
            if not workflow:
                raise ValueError('No active workflow found for deferral type')
            
            # Calculate expiry date
            expiry_date = self._calculate_expiry_date(deferral_data['deferal_type'])
            
            # Set priority based on document type
            priority = self._calculate_priority(deferral_data.get('document_id'))
            
            # Create deferral
            deferral = Deferal(
                deferal_type=deferral_data['deferal_type'],
                ref=ref,
                data=deferral_data.get('data'),
                document_id=deferral_data.get('document_id'),
                document_description=deferral_data.get('document_description'),
                expiry_date=expiry_date,
                workflow_id=workflow.id,
                created_by_id=deferral_data['created_by_id'],
                branch_code=deferral_data.get('branch_code'),
                customer_id=customer_id,
                priority=priority,
                status=DeferalStatus.ACTIVE
            )
            
            # Set to first workflow step
            if workflow.steps:
                first_step = min(workflow.steps, key=lambda x: x.step_order)
                deferral.current_step_id = first_step.id
                deferral.status = DeferalStatus.PENDING_APPROVAL
            
            db.session.add(deferral)
            db.session.commit()
            
            # Create audit log
            self._create_audit_log(
                user_id=deferral_data['created_by_id'],
                action='CREATE_DEFERRAL',
                entity_type='Deferal',
                entity_id=deferral.id,
                details=json.dumps({'ref': ref, 'type': deferral_data['deferal_type']})
            )
            
            return deferral
            
        except Exception as e:
            db.session.rollback()
            raise e
    
    def get_deferrals_for_user(self, user_id, branch_code=None, status_filter='', 
                              type_filter='', search='', page=1, per_page=25):
        """Get deferrals accessible to user with filters"""
        return self.repository.get_deferrals_with_filters(
            user_id=user_id,
            branch_code=branch_code,
            status_filter=status_filter,
            type_filter=type_filter,
            search=search,
            page=page,
            per_page=per_page
        )
    
    def get_deferral_for_user(self, deferral_id, user_id, branch_code=None):
        """Get single deferral with security check"""
        return self.repository.get_deferral_by_id(deferral_id, user_id, branch_code)
    
    def extend_deferral(self, deferral_id, user_id, extension_days=14, reason=''):
        """Extend deferral expiry date"""
        try:
            deferral = Deferal.query.get(deferral_id)
            if not deferral:
                raise ValueError('Deferral not found')
            
            # Check if extension is allowed
            config = DeferralConfig.query.filter_by(deferal_type=deferral.deferal_type).first()
            max_days = config.max_total_days if config else 49
            
            # Calculate total days from creation
            created_date = deferral.created_at.date()
            current_expiry = deferral.extended_expiry_date or deferral.expiry_date
            new_expiry = current_expiry + timedelta(days=extension_days)
            
            total_days = (new_expiry.date() - created_date).days
            if total_days > max_days:
                raise ValueError(f'Extension would exceed maximum allowed days ({max_days})')
            
            deferral.extended_expiry_date = new_expiry
            deferral.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Create audit log
            self._create_audit_log(
                user_id=user_id,
                action='EXTEND_DEFERRAL',
                entity_type='Deferal',
                entity_id=deferral_id,
                details=json.dumps({
                    'extension_days': extension_days,
                    'new_expiry': new_expiry.isoformat(),
                    'reason': reason
                })
            )
            
            return {'success': True, 'message': 'Deferral extended successfully'}
            
        except Exception as e:
            db.session.rollback()
            raise e
    
    def freeze_deferral(self, deferral_id, user_id, freeze_code, reason=''):
        """Freeze deferral at maximum period"""
        try:
            deferral = Deferal.query.get(deferral_id)
            if not deferral:
                raise ValueError('Deferral not found')
            
            deferral.status = DeferalStatus.FROZEN
            deferral.frozen_date = datetime.utcnow()
            deferral.freeze_code = freeze_code
            deferral.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            # Create audit log
            self._create_audit_log(
                user_id=user_id,
                action='FREEZE_DEFERRAL',
                entity_type='Deferal',
                entity_id=deferral_id,
                details=json.dumps({
                    'freeze_code': freeze_code,
                    'reason': reason
                })
            )
            
            return {'success': True, 'message': 'Deferral frozen successfully'}
            
        except Exception as e:
            db.session.rollback()
            raise e
    
    def upload_document(self, deferral_id, user_id, file):
        """Upload document attachment for deferral"""
        try:
            deferral = Deferal.query.get(deferral_id)
            if not deferral:
                raise ValueError('Deferral not found')
            
            # Validate file
            if not self._allowed_file(file.filename):
                raise ValueError('File type not allowed')
            
            # Generate unique filename with sanitized original name
            safe_filename = secure_filename(file.filename)
            if not safe_filename:  # Handle edge case where secure_filename returns empty
                safe_filename = 'uploaded_file'
            filename = str(uuid.uuid4()) + '_' + safe_filename
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            
            # Ensure upload directory exists
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            # Save file
            file.save(file_path)
            
            # Create attachment record
            attachment = DeferalAttachment(
                deferal_id=deferral_id,
                file_name=file.filename,
                file_path=file_path,
                file_size=os.path.getsize(file_path),
                uploaded_by=user_id
            )
            
            db.session.add(attachment)
            
            # Check if this regularizes the deferral
            if self._should_regularize(deferral):
                deferral.status = DeferalStatus.REGULARIZED
                deferral.regularized_date = datetime.utcnow()
            
            db.session.commit()
            
            # Create audit log
            self._create_audit_log(
                user_id=user_id,
                action='UPLOAD_DOCUMENT',
                entity_type='Deferal',
                entity_id=deferral_id,
                details=json.dumps({
                    'filename': file.filename,
                    'file_size': attachment.file_size
                })
            )
            
            return {'success': True, 'message': 'Document uploaded successfully'}
            
        except Exception as e:
            db.session.rollback()
            raise e
    
    def get_dashboard_stats(self, user_id):
        """Get dashboard statistics for user"""
        return self.repository.get_dashboard_statistics(user_id)
    
    def get_recent_deferrals(self, user_id, limit=10):
        """Get recent deferrals for user"""
        return self.repository.get_recent_deferrals(user_id, limit)
    
    def get_aging_analysis(self, user_id):
        """Get aging analysis data"""
        return self.repository.get_aging_analysis(user_id)
    
    def get_status_distribution(self, user_id):
        """Get status distribution for charts"""
        return self.repository.get_status_distribution(user_id)
    
    def get_aging_distribution(self, user_id):
        """Get aging distribution for charts"""
        return self.repository.get_aging_distribution(user_id)
    
    def get_trend_data(self, user_id):
        """Get trend data for charts"""
        return self.repository.get_trend_data(user_id)
    
    def get_aging_buckets(self, user_id, branch_code=None):
        """Get aging buckets data"""
        return self.repository.get_aging_buckets(user_id, branch_code)
    
    def update_aging_days(self):
        """Update aging days for all active deferrals (scheduled job)"""
        try:
            active_deferrals = Deferal.query.filter_by(status=DeferalStatus.ACTIVE).all()
            
            for deferral in active_deferrals:
                # Calculate working days from creation
                aging_days = self._calculate_working_days(deferral.created_at.date(), datetime.now().date())
                deferral.aging_days = aging_days
                
                # Check for expiry
                expiry_date = deferral.extended_expiry_date or deferral.expiry_date
                if datetime.now() > expiry_date:
                    deferral.status = DeferalStatus.EXPIRED
            
            db.session.commit()
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f'Error updating aging days: {str(e)}')
    
    def initialize_demo_data(self):
        """Initialize demo data for testing"""
        try:
            # Create demo users if they don't exist
            if not User.query.first():
                admin_user = User(
                    employee_id='ADMIN001',
                    username='admin001',
                    full_name='System Administrator',
                    email='admin@bank.com',
                    role='ADMIN',
                    branch_code='HEAD'
                )
                admin_user.set_password('admin123')
                
                cs_user = User(
                    employee_id='CS001',
                    username='cs001',
                    full_name='Customer Service Rep',
                    email='cs@bank.com',
                    role='CS',
                    branch_code='BR001'
                )
                cs_user.set_password('cs123')
                
                bm_user = User(
                    employee_id='BM001',
                    username='bm001',
                    full_name='Branch Manager',
                    email='bm@bank.com',
                    role='BM',
                    branch_code='BR001'
                )
                bm_user.set_password('bm123')
                
                db.session.add_all([admin_user, cs_user, bm_user])
            
            # Create deferral types if they don't exist
            if not DeferalType.query.first():
                types = [
                    DeferalType(name='Account Opening Deferrals', description='Handle document deferrals for new account openings', created_by_id=1),
                    DeferalType(name='Transaction Deferrals', description='Manage transaction-related document deferrals', created_by_id=1),
                    DeferalType(name='Security Items Deferrals', description='Track security-related document deferrals', created_by_id=1),
                    DeferalType(name='Merchant Deferrals', description='Handle merchant business unit document deferrals', created_by_id=1)
                ]
                db.session.add_all(types)
            
            # Create document master if it doesn't exist
            if not DocumentMaster.query.first():
                documents = [
                    DocumentMaster(document_name='Identity Proof', is_regulatory=True),
                    DocumentMaster(document_name='Address Proof', is_regulatory=True),
                    DocumentMaster(document_name='Income Proof', is_regulatory=False),
                    DocumentMaster(document_name='Bank Statement', is_regulatory=False),
                    DocumentMaster(document_name='PAN Card', is_regulatory=True),
                    DocumentMaster(document_name='Aadhar Card', is_regulatory=True)
                ]
                db.session.add_all(documents)
            
            # Create deferral configs
            if not DeferralConfig.query.first():
                for i in range(1, 5):
                    config = DeferralConfig(deferal_type=i)
                    db.session.add(config)
            
            db.session.commit()
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f'Error initializing demo data: {str(e)}')
    
    # Private helper methods
    def _generate_deferral_reference(self):
        """Generate unique deferral reference"""
        prefix = 'DEF'
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        suffix = str(uuid.uuid4())[:8].upper()
        return f'{prefix}{timestamp}{suffix}'
    
    def _calculate_expiry_date(self, deferal_type_id):
        """Calculate initial expiry date"""
        config = DeferralConfig.query.filter_by(deferal_type=deferal_type_id).first()
        days = config.initial_expiry_days if config else 14
        
        # Add working days only
        current_date = datetime.now().date()
        expiry_date = self._add_working_days(current_date, days)
        
        return datetime.combine(expiry_date, datetime.min.time())
    
    def _calculate_priority(self, document_id):
        """Calculate priority based on document type"""
        if document_id:
            document = DocumentMaster.query.get(document_id)
            if document and document.is_regulatory:
                return PriorityLevel.HIGH.value
        
        return PriorityLevel.MEDIUM.value
    
    def _add_working_days(self, start_date, days):
        """Add working days excluding weekends"""
        current_date = start_date
        days_added = 0
        
        while days_added < days:
            current_date += timedelta(days=1)
            # Skip weekends (Saturday=5, Sunday=6)
            if current_date.weekday() < 5:
                days_added += 1
        
        return current_date
    
    def _calculate_working_days(self, start_date, end_date):
        """Calculate working days between dates"""
        if start_date > end_date:
            return 0
        
        current_date = start_date
        working_days = 0
        
        while current_date <= end_date:
            if current_date.weekday() < 5:  # Monday=0, Friday=4
                working_days += 1
            current_date += timedelta(days=1)
        
        return working_days
    
    def _allowed_file(self, filename):
        """Check if file type is allowed"""
        ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'gif', 'txt'}
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
    
    def _should_regularize(self, deferral):
        """Check if deferral should be regularized after document upload"""
        # Business logic: regularize if required documents are uploaded
        # This is simplified - in practice, would check specific document requirements
        return len(deferral.attachments) > 0
    
    def _create_audit_log(self, user_id, action, entity_type, entity_id, details=None):
        """Create audit log entry"""
        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details
        )
        db.session.add(audit_log)
