"""
Seed script to populate database with initial data
"""
from app import create_app, db
from app.models.models import (
    DeferalType, User, WorkflowConfiguration, WorkflowStep, 
    WorkflowStepType, WorkflowStepUser, DeferralConfig, DocumentMaster
)
from app.models.enums import DeferalStatus

def seed_database():
    app = create_app()
    with app.app_context():
        # Create default user accounts
        admin_user = User()
        admin_user.employee_id = 'EMP001'
        admin_user.username = 'admin'
        admin_user.full_name = 'System Administrator'
        admin_user.email = 'admin@company.com'
        admin_user.role = 'ADMIN'
        admin_user.department = 'IT'
        admin_user.is_active = True
        admin_user.set_password('admin123')

        manager_user = User()
        manager_user.employee_id = 'EMP002'
        manager_user.username = 'manager'
        manager_user.full_name = 'Operations Manager'
        manager_user.email = 'manager@company.com'
        manager_user.role = 'BM'
        manager_user.department = 'Operations'
        manager_user.is_active = True
        manager_user.set_password('manager123')

        officer_user = User()
        officer_user.employee_id = 'EMP003'
        officer_user.username = 'officer'
        officer_user.full_name = 'Customer Officer'
        officer_user.email = 'officer@company.com'
        officer_user.role = 'CS'
        officer_user.department = 'Customer Service'
        officer_user.is_active = True
        officer_user.set_password('officer123')

        db.session.add_all([admin_user, manager_user, officer_user])
        db.session.commit()

        # Create deferral types
        account_opening = DeferalType()
        account_opening.name = 'Account Opening'
        account_opening.description = 'Deferrals for account opening document requirements'
        account_opening.is_active = True
        account_opening.created_by_id = admin_user.id

        transaction = DeferalType()
        transaction.name = 'Transaction'
        transaction.description = 'Deferrals for transaction-related documents'
        transaction.is_active = True
        transaction.created_by_id = admin_user.id

        security_items = DeferalType()
        security_items.name = 'Security Items'
        security_items.description = 'Deferrals for security-related documentation'
        security_items.is_active = True
        security_items.created_by_id = admin_user.id

        merchant = DeferalType()
        merchant.name = 'Merchant'
        merchant.description = 'Deferrals for merchant onboarding documents'
        merchant.is_active = True
        merchant.created_by_id = admin_user.id

        db.session.add_all([account_opening, transaction, security_items, merchant])
        db.session.commit()

        # Create workflow step types
        step_types_data = [
            ('Customer Service Review', 'Initial review by customer service'),
            ('Branch Manager Approval', 'Branch manager approval required'),
            ('Branch Operations Manager Approval', 'Branch operations manager approval'),
            ('Liability Service Center Processing', 'LSC processing and verification'),
            ('Central Service Operations Manager Review', 'CSOM review and approval'),
            ('Central Operations Approval', 'Final approval by central operations'),
            ('Merchant Business Unit Processing', 'MBU specific processing'),
            ('Financial Risk Management Review', 'FRM review and assessment')
        ]

        step_types = []
        for name, description in step_types_data:
            step_type = WorkflowStepType()
            step_type.name = name
            step_type.description = description
            step_type.is_active = True
            step_type.created_by_id = admin_user.id
            step_types.append(step_type)

        db.session.add_all(step_types)
        db.session.commit()

        # Create workflow configurations
        account_workflow = WorkflowConfiguration()
        account_workflow.deferal_type = account_opening.id
        account_workflow.name = 'Account Opening Approval Workflow'
        account_workflow.description = 'Standard workflow for account opening deferrals'
        account_workflow.is_active = True
        account_workflow.created_by_id = admin_user.id

        transaction_workflow = WorkflowConfiguration()
        transaction_workflow.deferal_type = transaction.id
        transaction_workflow.name = 'Transaction Approval Workflow'
        transaction_workflow.description = 'Standard workflow for transaction deferrals'
        transaction_workflow.is_active = True
        transaction_workflow.created_by_id = admin_user.id

        db.session.add_all([account_workflow, transaction_workflow])
        db.session.commit()

        # Create workflow steps
        step1 = WorkflowStep()
        step1.workflow_id = account_workflow.id
        step1.step_type = review_step.id
        step1.step_order = 1
        step1.is_active = True
        step1.is_required = True

        step2 = WorkflowStep()
        step2.workflow_id = account_workflow.id
        step2.step_type = approval_step.id
        step2.step_order = 2
        step2.is_active = True
        step2.is_required = True

        db.session.add_all([step1, step2])
        db.session.commit()

        # Assign users to workflow steps
        step1_user = WorkflowStepUser()
        step1_user.step_id = step1.id
        step1_user.user_id = officer_user.id
        step1_user.employee_id = officer_user.employee_id
        step1_user.user_name = officer_user.full_name
        step1_user.user_role = officer_user.role

        step2_user = WorkflowStepUser()
        step2_user.step_id = step2.id
        step2_user.user_id = manager_user.id
        step2_user.employee_id = manager_user.employee_id
        step2_user.user_name = manager_user.full_name
        step2_user.user_role = manager_user.role

        db.session.add_all([step1_user, step2_user])
        db.session.commit()

        # Create deferral configurations
        account_config = DeferralConfig()
        account_config.deferal_type = account_opening.id
        account_config.initial_expiry_days = 14
        account_config.extension_days = 14
        account_config.max_total_days = 49
        account_config.freeze_days = 49
        account_config.customer_notification_days = 35
        account_config.max_active_deferrals = 15
        account_config.is_active = True

        transaction_config = DeferralConfig()
        transaction_config.deferal_type = transaction.id
        transaction_config.initial_expiry_days = 7
        transaction_config.extension_days = 7
        transaction_config.max_total_days = 21
        transaction_config.freeze_days = 21
        transaction_config.customer_notification_days = 14
        transaction_config.max_active_deferrals = 10
        transaction_config.is_active = True

        db.session.add_all([account_config, transaction_config])
        db.session.commit()

        # Create document types
        doc1 = DocumentMaster()
        doc1.document_name = 'Identity Proof'
        doc1.is_regulatory = True
        doc1.is_active = True

        doc2 = DocumentMaster()
        doc2.document_name = 'Address Proof'
        doc2.is_regulatory = True
        doc2.is_active = True

        doc3 = DocumentMaster()
        doc3.document_name = 'Income Proof'
        doc3.is_regulatory = False
        doc3.is_active = True

        doc4 = DocumentMaster()
        doc4.document_name = 'Bank Statement'
        doc4.is_regulatory = False
        doc4.is_active = True

        doc5 = DocumentMaster()
        doc5.document_name = 'PAN Card'
        doc5.is_regulatory = True
        doc5.is_active = True

        doc6 = DocumentMaster()
        doc6.document_name = 'AADHAR Card'
        doc6.is_regulatory = True
        doc6.is_active = True

        documents = [doc1, doc2, doc3, doc4, doc5, doc6]

        db.session.add_all(documents)
        db.session.commit()

        print("Database seeded successfully!")
        print("Login credentials:")
        print("Admin: admin / admin123")
        print("Manager: manager / manager123")
        print("Officer: officer / officer123")

if __name__ == '__main__':
    seed_database()