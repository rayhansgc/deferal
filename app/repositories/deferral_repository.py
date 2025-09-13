"""
Deferral data access repository
"""
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_, desc, asc, text
from app import db
from app.models.models import Deferal, DeferalType, User, DocumentMaster
from app.models.enums import DeferalStatus
from .base_repository import BaseRepository

class DeferralRepository(BaseRepository):
    def __init__(self):
        super().__init__(Deferal)
    
    def get_deferrals_with_filters(self, user_id, branch_code=None, status_filter='', 
                                  type_filter='', search='', page=1, per_page=25):
        """Get deferrals with filters and pagination"""
        query = Deferal.query
        
        # Apply security filters based on user role
        user = User.query.get(user_id)
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            # Branch-based access for most users
            if branch_code:
                query = query.filter(Deferal.branch_code == branch_code)
        
        # Apply status filter
        if status_filter:
            try:
                status_enum = DeferalStatus(status_filter)
                query = query.filter(Deferal.status == status_enum)
            except ValueError:
                pass
        
        # Apply type filter
        if type_filter:
            query = query.filter(Deferal.deferal_type == int(type_filter))
        
        # Apply search filter
        if search:
            search_term = f'%{search}%'
            query = query.filter(
                or_(
                    Deferal.ref.ilike(search_term),
                    Deferal.customer_id.ilike(search_term),
                    Deferal.document_description.ilike(search_term)
                )
            )
        
        # Order by created date descending
        query = query.order_by(desc(Deferal.created_at))
        
        # Paginate
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        return {
            'deferrals': pagination.items,
            'pagination': {
                'page': pagination.page,
                'pages': pagination.pages,
                'per_page': pagination.per_page,
                'total': pagination.total,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev,
                'next_num': pagination.next_num,
                'prev_num': pagination.prev_num
            }
        }
    
    def get_deferral_by_id(self, deferral_id, user_id, branch_code=None):
        """Get single deferral with security check"""
        query = Deferal.query.filter_by(id=deferral_id)
        
        # Apply security filters
        user = User.query.get(user_id)
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if branch_code:
                query = query.filter(Deferal.branch_code == branch_code)
        
        return query.first()
    
    def count_active_deferrals_for_customer(self, customer_id):
        """Count active deferrals for a customer"""
        return Deferal.query.filter(
            Deferal.customer_id == customer_id,
            Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL])
        ).count()
    
    def get_dashboard_statistics(self, user_id):
        """Get dashboard statistics for user"""
        user = User.query.get(user_id)
        base_query = Deferal.query
        
        # Apply user-based filtering
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if user.branch_code:
                base_query = base_query.filter(Deferal.branch_code == user.branch_code)
        
        # Get status-wise counts
        total_deferrals = base_query.count()
        active_deferrals = base_query.filter(Deferal.status == DeferalStatus.ACTIVE).count()
        pending_approval = base_query.filter(Deferal.status == DeferalStatus.PENDING_APPROVAL).count()
        expired_deferrals = base_query.filter(Deferal.status == DeferalStatus.EXPIRED).count()
        regularized_deferrals = base_query.filter(Deferal.status == DeferalStatus.REGULARIZED).count()
        
        # Get aging statistics
        overdue_deferrals = base_query.filter(
            and_(
                Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL]),
                or_(
                    Deferal.extended_expiry_date < datetime.now(),
                    and_(
                        Deferal.extended_expiry_date.is_(None),
                        Deferal.expiry_date < datetime.now()
                    )
                )
            )
        ).count()
        
        # Get high priority deferrals
        high_priority = base_query.filter(
            and_(
                Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL]),
                Deferal.priority == 'High'
            )
        ).count()
        
        return {
            'total_deferrals': total_deferrals,
            'active_deferrals': active_deferrals,
            'pending_approval': pending_approval,
            'expired_deferrals': expired_deferrals,
            'regularized_deferrals': regularized_deferrals,
            'overdue_deferrals': overdue_deferrals,
            'high_priority': high_priority
        }
    
    def get_recent_deferrals(self, user_id, limit=10):
        """Get recent deferrals for user"""
        user = User.query.get(user_id)
        query = Deferal.query
        
        # Apply user-based filtering
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if user.branch_code:
                query = query.filter(Deferal.branch_code == user.branch_code)
        
        return query.order_by(desc(Deferal.created_at)).limit(limit).all()
    
    def get_aging_analysis(self, user_id):
        """Get aging analysis data"""
        user = User.query.get(user_id)
        base_query = Deferal.query.filter(
            Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL])
        )
        
        # Apply user-based filtering
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if user.branch_code:
                base_query = base_query.filter(Deferal.branch_code == user.branch_code)
        
        # Calculate aging buckets
        now = datetime.now()
        aging_buckets = {
            '0-14': 0,
            '15-28': 0,
            '29-42': 0,
            '43+': 0
        }
        
        deferrals = base_query.all()
        for deferral in deferrals:
            days_old = (now - deferral.created_at).days
            
            if days_old <= 14:
                aging_buckets['0-14'] += 1
            elif days_old <= 28:
                aging_buckets['15-28'] += 1
            elif days_old <= 42:
                aging_buckets['29-42'] += 1
            else:
                aging_buckets['43+'] += 1
        
        return aging_buckets
    
    def get_status_distribution(self, user_id):
        """Get status distribution for charts"""
        user = User.query.get(user_id)
        query = db.session.query(
            Deferal.status,
            func.count(Deferal.id).label('count')
        )
        
        # Apply user-based filtering
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if user.branch_code:
                query = query.filter(Deferal.branch_code == user.branch_code)
        
        results = query.group_by(Deferal.status).all()
        
        return {
            'labels': [result.status.value for result in results],
            'data': [result.count for result in results]
        }
    
    def get_aging_distribution(self, user_id):
        """Get aging distribution for charts"""
        user = User.query.get(user_id)
        base_query = Deferal.query.filter(
            Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL])
        )
        
        # Apply user-based filtering
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if user.branch_code:
                base_query = base_query.filter(Deferal.branch_code == user.branch_code)
        
        # Calculate aging buckets
        now = datetime.now()
        buckets = {'0-14': 0, '15-28': 0, '29-42': 0, '43+': 0}
        
        deferrals = base_query.all()
        for deferral in deferrals:
            days_old = (now - deferral.created_at).days
            
            if days_old <= 14:
                buckets['0-14'] += 1
            elif days_old <= 28:
                buckets['15-28'] += 1
            elif days_old <= 42:
                buckets['29-42'] += 1
            else:
                buckets['43+'] += 1
        
        return {
            'labels': list(buckets.keys()),
            'data': list(buckets.values())
        }
    
    def get_trend_data(self, user_id, days=30):
        """Get trend data for charts"""
        user = User.query.get(user_id)
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)
        
        query = db.session.query(
            func.date(Deferal.created_at).label('date'),
            func.count(Deferal.id).label('count')
        ).filter(
            func.date(Deferal.created_at).between(start_date, end_date)
        )
        
        # Apply user-based filtering
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if user.branch_code:
                query = query.filter(Deferal.branch_code == user.branch_code)
        
        results = query.group_by(func.date(Deferal.created_at)).all()
        
        # Create complete date range with zeros for missing dates
        date_range = []
        data_dict = {result.date: result.count for result in results}
        
        current_date = start_date
        labels = []
        data = []
        
        while current_date <= end_date:
            labels.append(current_date.strftime('%m/%d'))
            data.append(data_dict.get(current_date, 0))
            current_date += timedelta(days=1)
        
        return {
            'labels': labels,
            'data': data
        }
    
    def get_aging_buckets(self, user_id, branch_code=None):
        """Get detailed aging buckets data"""
        user = User.query.get(user_id)
        base_query = Deferal.query.filter(
            Deferal.status.in_([DeferalStatus.ACTIVE, DeferalStatus.PENDING_APPROVAL])
        )
        
        # Apply user-based filtering
        if user and user.role not in ['ADMIN', 'CSOM', 'CMO']:
            if branch_code:
                base_query = base_query.filter(Deferal.branch_code == branch_code)
        
        # Get deferrals with aging calculation
        now = datetime.now()
        deferrals = base_query.all()
        
        buckets = {
            '0-14': {'count': 0, 'deferrals': []},
            '15-28': {'count': 0, 'deferrals': []},
            '29-42': {'count': 0, 'deferrals': []},
            '43+': {'count': 0, 'deferrals': []}
        }
        
        for deferral in deferrals:
            days_old = (now - deferral.created_at).days
            
            deferral_info = {
                'id': deferral.id,
                'ref': deferral.ref,
                'customer_id': deferral.customer_id,
                'type': deferral.type_ref.name if deferral.type_ref else 'Unknown',
                'status': deferral.status.value,
                'days_old': days_old,
                'priority': deferral.priority
            }
            
            if days_old <= 14:
                buckets['0-14']['count'] += 1
                buckets['0-14']['deferrals'].append(deferral_info)
            elif days_old <= 28:
                buckets['15-28']['count'] += 1
                buckets['15-28']['deferrals'].append(deferral_info)
            elif days_old <= 42:
                buckets['29-42']['count'] += 1
                buckets['29-42']['deferrals'].append(deferral_info)
            else:
                buckets['43+']['count'] += 1
                buckets['43+']['deferrals'].append(deferral_info)
        
        return buckets
