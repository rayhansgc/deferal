"""
Database models for the deferral management system
"""
from datetime import datetime
from app import db
from .enums import DeferalStatus, ApprovalAction, NotificationType

class DeferalType(db.Model):
    __tablename__ = 'deferal_type'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, nullable=False)

    # Relationships
    deferrals = db.relationship('Deferal', backref='type_ref', lazy=True)
    configs = db.relationship('DeferralConfig', backref='type_ref', lazy=True)

    def __repr__(self):
        return f'<DeferalType {self.name}>'

class WorkflowConfiguration(db.Model):
    __tablename__ = 'workflow_configurations'

    id = db.Column(db.Integer, primary_key=True)
    deferal_type = db.Column(db.Integer, db.ForeignKey('deferal_type.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, nullable=False)

    # Relationships
    steps = db.relationship('WorkflowStep', backref='workflow', lazy=True, cascade='all, delete-orphan')
    deferrals = db.relationship('Deferal', backref='workflow_ref', lazy=True)

    def __repr__(self):
        return f'<WorkflowConfiguration {self.name}>'

class WorkflowStepType(db.Model):
    __tablename__ = 'workflow_step_type'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, nullable=False)

    # Relationships
    steps = db.relationship('WorkflowStep', backref='step_type_ref', lazy=True)

    def __repr__(self):
        return f'<WorkflowStepType {self.name}>'

class WorkflowStep(db.Model):
    __tablename__ = 'workflow_steps'

    id = db.Column(db.Integer, primary_key=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_configurations.id'), nullable=False)
    step_type = db.Column(db.Integer, db.ForeignKey('workflow_step_type.id'), nullable=False)
    step_order = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    is_required = db.Column(db.Boolean, default=True)

    # Relationships
    users = db.relationship('WorkflowStepUser', backref='step', lazy=True, cascade='all, delete-orphan')
    deferrals = db.relationship('Deferal', backref='current_step_ref', lazy=True)
    approvals = db.relationship('ApprovalHistory', backref='step_ref', lazy=True)

    def __repr__(self):
        return f'<WorkflowStep {self.step_order}>'

class WorkflowStepUser(db.Model):
    __tablename__ = 'workflow_step_users'

    id = db.Column(db.Integer, primary_key=True)
    step_id = db.Column(db.Integer, db.ForeignKey('workflow_steps.id'), nullable=False)
    user_id = db.Column(db.Integer, nullable=False)
    employee_id = db.Column(db.String(50))
    user_name = db.Column(db.String(100))
    user_role = db.Column(db.String(50))

    def __repr__(self):
        return f'<WorkflowStepUser {self.user_id}>'

class DeferralConfig(db.Model):
    __tablename__ = 'deferral_config'

    id = db.Column(db.Integer, primary_key=True)
    deferal_type = db.Column(db.Integer, db.ForeignKey('deferal_type.id'), nullable=False)
    initial_expiry_days = db.Column(db.Integer, default=14)
    extension_days = db.Column(db.Integer, default=14)
    max_total_days = db.Column(db.Integer, default=49)
    freeze_days = db.Column(db.Integer, default=49)
    customer_notification_days = db.Column(db.Integer, default=35)
    max_active_deferrals = db.Column(db.Integer, default=15)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<DeferralConfig {self.deferal_type}>'

class DocumentMaster(db.Model):
    __tablename__ = 'document_master'

    id = db.Column(db.Integer, primary_key=True)
    document_name = db.Column(db.String(100), nullable=False)
    is_regulatory = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    deferrals = db.relationship('Deferal', backref='document', lazy=True)

    def __repr__(self):
        return f'<DocumentMaster {self.document_name}>'

class Deferal(db.Model):
    __tablename__ = 'deferal'

    id = db.Column(db.Integer, primary_key=True)
    deferal_type = db.Column(db.Integer, db.ForeignKey('deferal_type.id'), nullable=False)
    ref = db.Column(db.String(50), unique=True, nullable=False)
    data = db.Column(db.Text)  # JSON string for different deferal types

    document_id = db.Column(db.Integer, db.ForeignKey('document_master.id'))
    document_description = db.Column(db.String(200))

    expiry_date = db.Column(db.DateTime, nullable=False)
    extended_expiry_date = db.Column(db.DateTime)
    regularized_date = db.Column(db.DateTime)
    frozen_date = db.Column(db.DateTime)

    aging_days = db.Column(db.Integer, default=0)
    is_exception_approval = db.Column(db.Boolean, default=False)
    freeze_code = db.Column(db.String(10))

    status = db.Column(db.Enum(DeferalStatus), default=DeferalStatus.DRAFT)
    current_step_id = db.Column(db.Integer, db.ForeignKey('workflow_steps.id'), nullable=True)
    locked_by_id = db.Column(db.Integer, nullable=True)
    workflow_id = db.Column(db.Integer, db.ForeignKey('workflow_configurations.id'), nullable=False)
    created_by_id = db.Column(db.Integer, nullable=False)
    branch_code = db.Column(db.String(10))
    customer_id = db.Column(db.String(50))
    priority = db.Column(db.String(20), default='Medium')

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    attachments = db.relationship('DeferalAttachment', backref='deferal', lazy=True, cascade='all, delete-orphan')
    notifications = db.relationship('DeferralNotification', backref='deferal', lazy=True, cascade='all, delete-orphan')
    approvals = db.relationship('ApprovalHistory', backref='deferal_ref', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Deferal {self.ref}>'

class DeferalAttachment(db.Model):
    __tablename__ = 'deferal_attachments'

    id = db.Column(db.Integer, primary_key=True)
    deferal_id = db.Column(db.Integer, db.ForeignKey('deferal.id'), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    uploaded_by = db.Column(db.Integer, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<DeferalAttachment {self.file_name}>'

class DeferralNotification(db.Model):
    __tablename__ = 'deferal_notifications'

    id = db.Column(db.Integer, primary_key=True)
    deferal_id = db.Column(db.Integer, db.ForeignKey('deferal.id'), nullable=False)
    notification_type = db.Column(db.Enum(NotificationType), nullable=False)
    recipient = db.Column(db.String(120), nullable=False)
    subject = db.Column(db.String(200))
    message = db.Column(db.Text)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_sent = db.Column(db.Boolean, default=False)
    error_message = db.Column(db.Text)

    def __repr__(self):
        return f'<DeferralNotification {self.notification_type.value}>'

class ApprovalHistory(db.Model):
    __tablename__ = 'approval_history'

    id = db.Column(db.Integer, primary_key=True)
    deferal_id = db.Column(db.Integer, db.ForeignKey('deferal.id'), nullable=False)
    step_id = db.Column(db.Integer, db.ForeignKey('workflow_steps.id'), nullable=True)
    approver_id = db.Column(db.Integer, nullable=False)
    approver_name = db.Column(db.String(100))
    approver_role = db.Column(db.String(50))
    action = db.Column(db.Enum(ApprovalAction), nullable=False)
    comments = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<ApprovalHistory {self.action.value}>'

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    user_name = db.Column(db.String(100))
    action = db.Column(db.String(100), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer)
    details = db.Column(db.Text)  # JSON string
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<AuditLog {self.action}>'

# User model for authentication
class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(50), unique=True, nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), nullable=False)
    department = db.Column(db.String(50))
    branch_code = db.Column(db.String(10))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        """Set password hash using secure werkzeug password hashing"""
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Check if provided password matches the hash"""
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'