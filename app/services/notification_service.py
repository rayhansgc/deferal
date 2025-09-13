"""
Notification service for email and system notifications
"""
from datetime import datetime, timedelta
from flask import current_app
from app import db
from app.models.models import Deferal, DeferralNotification, DeferralConfig, User
from app.models.enums import DeferalStatus, NotificationType
import smtplib
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart

class NotificationService:
    def __init__(self):
        self.mail_server = current_app.config.get('MAIL_SERVER')
        self.mail_port = current_app.config.get('MAIL_PORT', 587)
        self.mail_username = current_app.config.get('MAIL_USERNAME')
        self.mail_password = current_app.config.get('MAIL_PASSWORD')
        self.mail_use_tls = current_app.config.get('MAIL_USE_TLS', True)
    
    def send_aging_notifications(self):
        """Send notifications based on aging thresholds"""
        try:
            # Notification thresholds (12, 14, 26, 28, 35, 42, 49 days)
            thresholds = [12, 14, 26, 28, 35, 42, 49]
            
            for threshold in thresholds:
                # Find deferrals at this threshold
                deferrals = self._get_deferrals_at_threshold(threshold)
                
                for deferral in deferrals:
                    if threshold == 35:
                        # Customer notification at 35 days
                        self._send_customer_notification(deferral)
                    else:
                        # Internal notifications
                        self._send_internal_notification(deferral, threshold)
            
            current_app.logger.info('Aging notifications processed successfully')
            
        except Exception as e:
            current_app.logger.error(f'Error sending aging notifications: {str(e)}')
    
    def send_expiry_reminders(self):
        """Send proactive expiry reminders"""
        try:
            # Get deferrals expiring in next 3 days
            expiring_soon = self._get_expiring_deferrals(days_ahead=3)
            
            for deferral in expiring_soon:
                self._send_expiry_reminder(deferral)
            
            current_app.logger.info('Expiry reminders sent successfully')
            
        except Exception as e:
            current_app.logger.error(f'Error sending expiry reminders: {str(e)}')
    
    def send_status_update_notification(self, deferral_id, status_change, user_id):
        """Send notification for status updates"""
        try:
            deferral = Deferal.query.get(deferral_id)
            if not deferral:
                return
            
            # Get stakeholders to notify
            stakeholders = self._get_stakeholders(deferral)
            
            for stakeholder in stakeholders:
                self._send_status_update_email(
                    deferral=deferral,
                    recipient=stakeholder,
                    status_change=status_change,
                    updated_by=user_id
                )
            
        except Exception as e:
            current_app.logger.error(f'Error sending status update notification: {str(e)}')
    
    def send_approval_notification(self, deferral_id, approver_id, action):
        """Send notification for approval actions"""
        try:
            deferral = Deferal.query.get(deferral_id)
            approver = User.query.get(approver_id)
            
            if not deferral or not approver:
                return
            
            # Notify creator
            creator = User.query.get(deferral.created_by_id)
            if creator:
                self._send_approval_result_email(
                    deferral=deferral,
                    recipient=creator,
                    approver=approver,
                    action=action
                )
            
            # Notify next approver if workflow continues
            if deferral.current_step_id and action == 'approve':
                next_approvers = self._get_step_approvers(deferral.current_step_id)
                for approver_info in next_approvers:
                    self._send_pending_approval_email(deferral, approver_info)
            
        except Exception as e:
            current_app.logger.error(f'Error sending approval notification: {str(e)}')
    
    def create_notification_record(self, deferral_id, notification_type, recipient, 
                                 subject, message):
        """Create notification record in database"""
        try:
            notification = DeferralNotification(
                deferal_id=deferral_id,
                notification_type=notification_type,
                recipient=recipient,
                subject=subject,
                message=message,
                is_sent=False
            )
            
            db.session.add(notification)
            db.session.commit()
            
            return notification
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f'Error creating notification record: {str(e)}')
            return None
    
    def send_email_notification(self, to_email, subject, message, deferral_id=None):
        """Send email notification"""
        try:
            if not self.mail_server or not self.mail_username:
                current_app.logger.warning('Email configuration missing')
                return False
            
            # Create notification record
            if deferral_id:
                notification = self.create_notification_record(
                    deferral_id=deferral_id,
                    notification_type=NotificationType.EMAIL,
                    recipient=to_email,
                    subject=subject,
                    message=message
                )
            
            # Create email message
            msg = MimeMultipart()
            msg['From'] = self.mail_username
            msg['To'] = to_email
            msg['Subject'] = subject
            
            msg.attach(MimeText(message, 'html'))
            
            # Send email
            server = smtplib.SMTP(self.mail_server, self.mail_port)
            if self.mail_use_tls:
                server.starttls()
            
            server.login(self.mail_username, self.mail_password)
            server.send_message(msg)
            server.quit()
            
            # Update notification record
            if deferral_id and notification:
                notification.is_sent = True
                notification.sent_at = datetime.utcnow()
                db.session.commit()
            
            return True
            
        except Exception as e:
            current_app.logger.error(f'Error sending email: {str(e)}')
            
            # Update notification record with error
            if deferral_id and 'notification' in locals():
                notification.error_message = str(e)
                db.session.commit()
            
            return False
    
    # Private helper methods
    def _get_deferrals_at_threshold(self, threshold_days):
        """Get deferrals at specific aging threshold"""
        target_date = datetime.now() - timedelta(days=threshold_days)
        
        return Deferal.query.filter(
            Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL]),
            Deferal.created_at.between(
                target_date.replace(hour=0, minute=0, second=0),
                target_date.replace(hour=23, minute=59, second=59)
            )
        ).all()
    
    def _get_expiring_deferrals(self, days_ahead=3):
        """Get deferrals expiring within specified days"""
        future_date = datetime.now() + timedelta(days=days_ahead)
        
        return Deferal.query.filter(
            Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL]),
            db.or_(
                Deferal.extended_expiry_date <= future_date,
                db.and_(
                    Deferal.extended_expiry_date.is_(None),
                    Deferal.expiry_date <= future_date
                )
            )
        ).all()
    
    def _send_customer_notification(self, deferral):
        """Send notification to customer at 35 days"""
        subject = f"Document Submission Reminder - Ref: {deferral.ref}"
        message = f"""
        <h3>Document Submission Reminder</h3>
        <p>Dear Customer,</p>
        <p>This is a reminder that your document submission for reference number <strong>{deferral.ref}</strong> is approaching the maximum allowed period.</p>
        <p><strong>Details:</strong></p>
        <ul>
            <li>Reference: {deferral.ref}</li>
            <li>Type: {deferral.type_ref.name if deferral.type_ref else 'N/A'}</li>
            <li>Created: {deferral.created_at.strftime('%d/%m/%Y')}</li>
            <li>Current Age: {deferral.aging_days} days</li>
        </ul>
        <p>Please submit the required documents as soon as possible to avoid any inconvenience.</p>
        <p>Thank you for your cooperation.</p>
        """
        
        # In a real system, you would get customer email from customer data
        customer_email = f"customer_{deferral.customer_id}@example.com"
        
        self.send_email_notification(
            to_email=customer_email,
            subject=subject,
            message=message,
            deferral_id=deferral.id
        )
    
    def _send_internal_notification(self, deferral, threshold):
        """Send internal notification to relevant staff"""
        subject = f"Deferral Aging Alert - {threshold} Days - Ref: {deferral.ref}"
        message = f"""
        <h3>Deferral Aging Alert</h3>
        <p>A deferral has reached the {threshold}-day aging threshold:</p>
        <p><strong>Details:</strong></p>
        <ul>
            <li>Reference: {deferral.ref}</li>
            <li>Type: {deferral.type_ref.name if deferral.type_ref else 'N/A'}</li>
            <li>Status: {deferral.status.value}</li>
            <li>Created: {deferral.created_at.strftime('%d/%m/%Y')}</li>
            <li>Age: {threshold} days</li>
            <li>Branch: {deferral.branch_code}</li>
        </ul>
        <p>Please take appropriate action to resolve this deferral.</p>
        """
        
        # Get relevant staff based on deferral type and branch
        staff_emails = self._get_relevant_staff_emails(deferral)
        
        for email in staff_emails:
            self.send_email_notification(
                to_email=email,
                subject=subject,
                message=message,
                deferral_id=deferral.id
            )
    
    def _send_expiry_reminder(self, deferral):
        """Send expiry reminder notification"""
        expiry_date = deferral.extended_expiry_date or deferral.expiry_date
        days_remaining = (expiry_date.date() - datetime.now().date()).days
        
        subject = f"Deferral Expiry Warning - {days_remaining} days remaining - Ref: {deferral.ref}"
        message = f"""
        <h3>Deferral Expiry Warning</h3>
        <p>A deferral is approaching expiry in {days_remaining} day(s):</p>
        <p><strong>Details:</strong></p>
        <ul>
            <li>Reference: {deferral.ref}</li>
            <li>Type: {deferral.type_ref.name if deferral.type_ref else 'N/A'}</li>
            <li>Expiry Date: {expiry_date.strftime('%d/%m/%Y')}</li>
            <li>Days Remaining: {days_remaining}</li>
        </ul>
        <p><strong>Action Required:</strong> Please resolve or extend this deferral before expiry.</p>
        """
        
        # Get relevant staff
        staff_emails = self._get_relevant_staff_emails(deferral)
        
        for email in staff_emails:
            self.send_email_notification(
                to_email=email,
                subject=subject,
                message=message,
                deferral_id=deferral.id
            )
    
    def _get_stakeholders(self, deferral):
        """Get stakeholders to notify for a deferral"""
        stakeholders = []
        
        # Creator
        creator = User.query.get(deferral.created_by_id)
        if creator:
            stakeholders.append(creator)
        
        # Current step approvers
        if deferral.current_step_id:
            approvers = self._get_step_approvers(deferral.current_step_id)
            stakeholders.extend(approvers)
        
        return stakeholders
    
    def _get_step_approvers(self, step_id):
        """Get approvers for a workflow step"""
        from app.models.models import WorkflowStepUser
        
        step_users = WorkflowStepUser.query.filter_by(step_id=step_id).all()
        approvers = []
        
        for step_user in step_users:
            user = User.query.get(step_user.user_id)
            if user:
                approvers.append(user)
        
        return approvers
    
    def _get_relevant_staff_emails(self, deferral):
        """Get relevant staff emails based on deferral"""
        emails = []
        
        # Branch-based staff
        if deferral.branch_code:
            branch_staff = User.query.filter_by(
                branch_code=deferral.branch_code,
                is_active=True
            ).all()
            
            emails.extend([user.email for user in branch_staff if user.email])
        
        # Add central operations for high priority
        if deferral.priority == 'High':
            central_staff = User.query.filter(
                User.role.in_(['CSOM', 'CMO']),
                User.is_active == True
            ).all()
            
            emails.extend([user.email for user in central_staff if user.email])
        
        return list(set(emails))  # Remove duplicates
    
    def _send_status_update_email(self, deferral, recipient, status_change, updated_by):
        """Send status update email"""
        updater = User.query.get(updated_by)
        updater_name = updater.name if updater else 'System'
        
        subject = f"Deferral Status Update - Ref: {deferral.ref}"
        message = f"""
        <h3>Deferral Status Update</h3>
        <p>The status of deferral <strong>{deferral.ref}</strong> has been updated:</p>
        <p><strong>New Status:</strong> {status_change}</p>
        <p><strong>Updated By:</strong> {updater_name}</p>
        <p><strong>Date:</strong> {datetime.now().strftime('%d/%m/%Y %H:%M')}</p>
        <p>Please login to the system to view full details.</p>
        """
        
        self.send_email_notification(
            to_email=recipient.email,
            subject=subject,
            message=message,
            deferral_id=deferral.id
        )
    
    def _send_approval_result_email(self, deferral, recipient, approver, action):
        """Send approval result email"""
        subject = f"Deferral {action.title()}d - Ref: {deferral.ref}"
        message = f"""
        <h3>Deferral {action.title()}</h3>
        <p>Your deferral <strong>{deferral.ref}</strong> has been {action}d:</p>
        <p><strong>Approver:</strong> {approver.name}</p>
        <p><strong>Action:</strong> {action.title()}</p>
        <p><strong>Date:</strong> {datetime.now().strftime('%d/%m/%Y %H:%M')}</p>
        <p>Please login to the system to view full details and take any required action.</p>
        """
        
        self.send_email_notification(
            to_email=recipient.email,
            subject=subject,
            message=message,
            deferral_id=deferral.id
        )
    
    def _send_pending_approval_email(self, deferral, approver):
        """Send pending approval email"""
        subject = f"Approval Required - Ref: {deferral.ref}"
        message = f"""
        <h3>Approval Required</h3>
        <p>A deferral requires your approval:</p>
        <p><strong>Reference:</strong> {deferral.ref}</p>
        <p><strong>Type:</strong> {deferral.type_ref.name if deferral.type_ref else 'N/A'}</p>
        <p><strong>Created:</strong> {deferral.created_at.strftime('%d/%m/%Y')}</p>
        <p><strong>Age:</strong> {deferral.aging_days} days</p>
        <p>Please login to the system to review and take action.</p>
        """
        
        self.send_email_notification(
            to_email=approver.email,
            subject=subject,
            message=message,
            deferral_id=deferral.id
        )
