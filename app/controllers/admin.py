"""
Admin controller for configuration and management
"""
from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, flash
from app.services.deferral_service import DeferralService
from app.services.workflow_service import WorkflowService
from app.models.models import DeferalType, WorkflowConfiguration, DocumentMaster, DeferralConfig, User
from app.models.enums import UserRole
from app import db

bp = Blueprint('admin', __name__)


@bp.route('/')
def admin_dashboard():
    """Admin dashboard"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        flash('Access denied', 'error')
        return redirect(url_for('main.index'))

    # Get system statistics with proper error handling
    try:
        from app.models.models import Deferal
        stats = {
            'total_deferrals': Deferal.query.count(),
            'active_users': User.query.filter_by(is_active=True).count(),
            'deferral_types': DeferalType.query.filter_by(is_active=True).count(),
            'document_types': DocumentMaster.query.filter_by(is_active=True).count()
        }
    except Exception as e:
        # Handle database connection issues gracefully
        stats = {
            'total_deferrals': 0,
            'active_users': 0,
            'deferral_types': 0,
            'document_types': 0
        }
        flash(f'Database connection issue: {str(e)}', 'error')

    return render_template('admin/dashboard.html', stats=stats)


@bp.route('/config')
def configuration():
    """Configuration management"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        flash('Access denied', 'error')
        return redirect(url_for('main.index'))

    try:
        deferral_types = DeferalType.query.all()
        workflows = WorkflowConfiguration.query.all()
        documents = DocumentMaster.query.all()
        configs = DeferralConfig.query.all()
    except Exception as e:
        flash(f'Database connection issue: {str(e)}', 'error')
        deferral_types = []
        workflows = []
        documents = []
        configs = []

    return render_template('admin/config.html',
                           deferral_types=deferral_types,
                           workflows=workflows,
                           documents=documents,
                           configs=configs)


@bp.route('/deferral-types', methods=['GET', 'POST'])
def manage_deferral_types():
    """Manage deferral types"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    if request.method == 'POST':
        try:
            data = request.json

            if data.get('id'):
                # Update existing
                deferral_type = DeferalType.query.get(data['id'])
                if deferral_type:
                    deferral_type.name = data['name']
                    deferral_type.description = data['description']
                    deferral_type.is_active = data.get('is_active', True)
            else:
                # Create new
                deferral_type = DeferalType(name=data['name'],
                                            description=data['description'],
                                            is_active=data.get(
                                                'is_active', True),
                                            created_by_id=session['user_id'])
                db.session.add(deferral_type)

            db.session.commit()
            return jsonify({
                'success': True,
                'message': 'Deferral type saved successfully'
            })

        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 400

    # GET - return list
    deferral_types = DeferalType.query.all()
    return jsonify([{
        'id': dt.id,
        'name': dt.name,
        'description': dt.description,
        'is_active': dt.is_active,
        'created_at': dt.created_at.isoformat()
    } for dt in deferral_types])


@bp.route('/documents', methods=['GET', 'POST'])
def manage_documents():
    """Manage document master"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    if request.method == 'POST':
        try:
            data = request.json

            if data.get('id'):
                # Update existing
                document = DocumentMaster.query.get(data['id'])
                if document:
                    document.document_name = data['document_name']
                    document.is_regulatory = data.get('is_regulatory', False)
                    document.is_active = data.get('is_active', True)
            else:
                # Create new
                document = DocumentMaster(
                    document_name=data['document_name'],
                    is_regulatory=data.get('is_regulatory', False),
                    is_active=data.get('is_active', True))
                db.session.add(document)

            db.session.commit()
            return jsonify({
                'success': True,
                'message': 'Document saved successfully'
            })

        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 400

    # GET - return list
    documents = DocumentMaster.query.all()
    return jsonify([{
        'id': doc.id,
        'document_name': doc.document_name,
        'is_regulatory': doc.is_regulatory,
        'is_active': doc.is_active,
        'created_at': doc.created_at.isoformat()
    } for doc in documents])


@bp.route('/workflows', methods=['GET', 'POST'])
def manage_workflows():
    """Manage workflow configurations"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    workflow_service = WorkflowService()

    if request.method == 'POST':
        try:
            data = request.json

            result = workflow_service.create_or_update_workflow(
                data, session['user_id'])
            return jsonify(result)

        except Exception as e:
            return jsonify({'error': str(e)}), 400

    # GET - return workflows with steps
    workflows = workflow_service.get_all_workflows()
    return jsonify(workflows)

@bp.route('/workflow-step-types')
def get_workflow_step_types():
    """Get workflow step types for workflow creation"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    from app.models.models import WorkflowStepType
    step_types = WorkflowStepType.query.filter_by(is_active=True).all()
    return jsonify([{
        'id': st.id,
        'name': st.name,
        'description': st.description
    } for st in step_types])

@bp.route('/available-users')
def get_available_users():
    """Get users available for workflow assignment"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    users = User.query.filter_by(is_active=True).all()
    return jsonify([{
        'id': user.id,
        'employee_id': user.employee_id,
        'full_name': user.full_name,
        'role': user.role,
        'branch_code': user.branch_code
    } for user in users])

@bp.route('/step-types', methods=['GET', 'POST'])
def manage_step_types():
    """Manage workflow step types"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    if request.method == 'POST':
        try:
            data = request.json
            from app.models.models import WorkflowStepType

            if data.get('id'):
                # Update existing
                step_type = WorkflowStepType.query.get(data['id'])
                if step_type:
                    step_type.name = data['name']
                    step_type.description = data['description']
                    step_type.is_active = data.get('is_active', True)
            else:
                # Create new
                step_type = WorkflowStepType(
                    name=data['name'],
                    description=data['description'],
                    is_active=data.get('is_active', True),
                    created_by_id=session['user_id']
                )
                db.session.add(step_type)

            db.session.commit()
            return jsonify({
                'success': True,
                'message': 'Step type saved successfully'
            })

        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 400

    # GET - return list
    from app.models.models import WorkflowStepType
    step_types = WorkflowStepType.query.all()
    return jsonify([{
        'id': st.id,
        'name': st.name,
        'description': st.description,
        'is_active': st.is_active,
        'created_at': st.created_at.isoformat()
    } for st in step_types])


@bp.route('/users', methods=['GET', 'POST'])
def manage_users():
    """Manage system users"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    if request.method == 'POST':
        try:
            data = request.json

            if data.get('id'):
                # Update existing
                user = User.query.get(data['id'])
                if user:
                    user.full_name = data['name']
                    user.email = data['email']
                    user.role = data['role']
                    user.branch_code = data.get('branch_code')
                    user.is_active = data.get('is_active', True)
            else:
                # Create new
                user = User(employee_id=data['employee_id'],
                            full_name=data['name'],
                            email=data['email'],
                            role=data['role'],
                            branch_code=data.get('branch_code'),
                            is_active=data.get('is_active', True))
                db.session.add(user)

            db.session.commit()
            return jsonify({
                'success': True,
                'message': 'User saved successfully'
            })

        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 400

    # GET - return users
    users = User.query.all()
    return jsonify([{
        'id': user.id,
        'employee_id': user.employee_id,
        'name': user.full_name,
        'email': user.email,
        'role': user.role,
        'branch_code': user.branch_code,
        'is_active': user.is_active,
        'created_at': user.created_at.isoformat()
    } for user in users])


@bp.route('/system-settings', methods=['GET', 'POST'])
def system_settings():
    """Manage system-wide settings"""
    if 'user_id' not in session or session.get('user_role') != 'ADMIN':
        return jsonify({'error': 'Access denied'}), 403

    if request.method == 'POST':
        try:
            data = request.json

            # Update deferral configurations
            for config_data in data.get('deferral_configs', []):
                config = DeferralConfig.query.filter_by(
                    deferal_type=config_data['deferal_type']).first()

                if config:
                    config.initial_expiry_days = config_data[
                        'initial_expiry_days']
                    config.extension_days = config_data['extension_days']
                    config.max_total_days = config_data['max_total_days']
                    config.customer_notification_days = config_data[
                        'customer_notification_days']
                    config.max_active_deferrals = config_data[
                        'max_active_deferrals']
                else:
                    config = DeferralConfig(
                        deferal_type=config_data['deferal_type'],
                        initial_expiry_days=config_data['initial_expiry_days'],
                        extension_days=config_data['extension_days'],
                        max_total_days=config_data['max_total_days'],
                        customer_notification_days=config_data[
                            'customer_notification_days'],
                        max_active_deferrals=config_data[
                            'max_active_deferrals'])
                    db.session.add(config)

            db.session.commit()
            return jsonify({
                'success': True,
                'message': 'Settings saved successfully'
            })

        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 400

    # GET - return current settings
    configs = DeferralConfig.query.all()
    return jsonify({
        'deferral_configs': [{
            'id':
            config.id,
            'deferal_type':
            config.deferal_type,
            'initial_expiry_days':
            config.initial_expiry_days,
            'extension_days':
            config.extension_days,
            'max_total_days':
            config.max_total_days,
            'customer_notification_days':
            config.customer_notification_days,
            'max_active_deferrals':
            config.max_active_deferrals
        } for config in configs]
    })
