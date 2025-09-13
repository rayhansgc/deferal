"""
Enumeration classes for the deferral system
"""
import enum

class DeferalStatus(enum.Enum):
    ACTIVE = 'Active'
    EXPIRED = 'Expired'
    REGULARIZED = 'Regularized'
    FROZEN = 'Frozen'
    PENDING_APPROVAL = 'Pending Approval'
    RETURNED = 'Returned'
    EXCEPTION_APPROVAL = 'Exception Approval'
    DRAFT = 'Draft'

class ApprovalAction(enum.Enum):
    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_MODIFICATION = "request_modification"

class DeferalTypeEnum(enum.Enum):
    ACCOUNT_OPENING = 'Account Opening Deferrals'
    TRANSACTION = 'Transaction Deferrals'
    SECURITY_ITEMS = 'Security Items Deferrals'
    MERCHANT = 'Merchant Deferrals'

class UserRole(enum.Enum):
    CS = 'Customer Service'
    BM = 'Branch Manager'
    BOM = 'Branch Operations Manager'
    LSC = 'Liability Service Center'
    CSOM = 'Central Service Operations Manager'
    CMO = 'Central Operations'
    MBU = 'Merchant Business Unit'
    FRM = 'Financial Risk Management'
    ADMIN = 'System Administrator'

class NotificationType(enum.Enum):
    EMAIL = 'EMAIL'
    SMS = 'SMS'
    SYSTEM = 'SYSTEM'

class PriorityLevel(enum.Enum):
    LOW = 'Low'
    MEDIUM = 'Medium'
    HIGH = 'High'
    CRITICAL = 'Critical'
