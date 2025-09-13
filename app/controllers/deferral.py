"""
Deferral management controller
"""
from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, flash, send_file
from app.services.deferral_service import DeferralService
from app.services.workflow_service import WorkflowService
from app.models.models import DeferalType, DocumentMaster, WorkflowConfiguration, DeferalAttachment
from app.models.enums import DeferalStatus
import json
import os

bp = Blueprint('deferral', __name__)

@bp.route('/')
def list_deferrals():
    """List deferrals with filters"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    # Get filter parameters
    status_filter = request.args.get('status', '')
    type_filter = request.args.get('type', '')
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)
    
    deferral_service = DeferralService()
    
    # Get filtered deferrals
    result = deferral_service.get_deferrals_for_user(
        user_id=session['user_id'],
        branch_code=session.get('branch_code'),
        status_filter=status_filter,
        type_filter=type_filter,
        search=search,
        page=page
    )
    
    # Get filter options
    deferral_types = DeferalType.query.filter_by(is_active=True).all()
    
    return render_template('deferrals/list.html',
                         deferrals=result['deferrals'],
                         pagination=result['pagination'],
                         deferral_types=deferral_types,
                         current_filters={
                             'status': status_filter,
                             'type': type_filter,
                             'search': search
                         })

@bp.route('/create', methods=['GET', 'POST'])
def create_deferral():
    """Create new deferral"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    if request.method == 'POST':
        try:
            deferral_service = DeferralService()
            
            # Prepare deferral data
            deferral_data = {
                'deferal_type': int(request.form.get('deferal_type')),
                'document_id': request.form.get('document_id') if request.form.get('document_id') else None,
                'document_description': request.form.get('document_description'),
                'customer_id': request.form.get('customer_id'),
                'branch_code': session.get('branch_code'),
                'created_by_id': session['user_id']
            }
            
            # Type-specific data handling
            deferal_type_id = int(request.form.get('deferal_type'))
            type_specific_data = {}
            
            if deferal_type_id == 1:  # Account Opening
                type_specific_data = {
                    'account_number': request.form.get('account_number'),
                    'account_type': request.form.get('account_type'),
                    'opening_amount': request.form.get('opening_amount')
                }
            elif deferal_type_id == 2:  # Transaction
                type_specific_data = {
                    'transaction_ref': request.form.get('transaction_ref'),
                    'transaction_amount': request.form.get('transaction_amount'),
                    'transaction_type': request.form.get('transaction_type')
                }
            elif deferal_type_id == 3:  # Security Items
                type_specific_data = {
                    'security_item_type': request.form.get('security_item_type'),
                    'security_ref': request.form.get('security_ref')
                }
            elif deferal_type_id == 4:  # Merchant
                type_specific_data = {
                    'merchant_name': request.form.get('merchant_name'),
                    'merchant_id': request.form.get('merchant_id'),
                    'business_type': request.form.get('business_type')
                }
            
            deferral_data['data'] = json.dumps(type_specific_data)
            
            # Create deferral
            deferral = deferral_service.create_deferral(deferral_data)
            
            flash('Deferral created successfully', 'success')
            return redirect(url_for('deferral.view_deferral', deferral_id=deferral.id))
            
        except Exception as e:
            flash(f'Error creating deferral: {str(e)}', 'error')
    
    # GET request - show form
    deferral_types = DeferalType.query.filter_by(is_active=True).all()
    documents = DocumentMaster.query.filter_by(is_active=True).all()
    
    return render_template('deferrals/create.html',
                         deferral_types=deferral_types,
                         documents=documents)

@bp.route('/<int:deferral_id>')
def view_deferral(deferral_id):
    """View deferral details"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    deferral_service = DeferralService()
    workflow_service = WorkflowService()
    
    # Get deferral with security check
    deferral = deferral_service.get_deferral_for_user(
        deferral_id, 
        session['user_id'], 
        session.get('branch_code')
    )
    
    if not deferral:
        flash('Deferral not found or access denied', 'error')
        return redirect(url_for('deferral.list_deferrals'))
    
    # Get workflow information
    workflow_info = workflow_service.get_workflow_status(deferral_id)
    
    # Parse JSON data
    parsed_data = {}
    if deferral.data:
        try:
            parsed_data = json.loads(deferral.data)
        except:
            pass
    
    # Check if user can approve current step
    can_approve = workflow_service.can_user_approve_step(
        deferral.current_step_id,
        session['user_id']
    )
    
    return render_template('deferrals/view.html',
                         deferral=deferral,
                         parsed_data=parsed_data,
                         workflow_info=workflow_info,
                         can_approve=can_approve)

@bp.route('/<int:deferral_id>/approve', methods=['POST'])
def approve_deferral(deferral_id):
    """Approve deferral step"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        workflow_service = WorkflowService()
        
        action = request.json.get('action')
        comments = request.json.get('comments', '')
        
        result = workflow_service.process_approval(
            deferral_id=deferral_id,
            user_id=session['user_id'],
            action=action,
            comments=comments
        )
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@bp.route('/<int:deferral_id>/extend', methods=['POST'])
def extend_deferral(deferral_id):
    """Extend deferral expiry"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        deferral_service = DeferralService()
        
        extension_days = request.json.get('extension_days', 14)
        reason = request.json.get('reason', '')
        
        result = deferral_service.extend_deferral(
            deferral_id=deferral_id,
            user_id=session['user_id'],
            extension_days=extension_days,
            reason=reason
        )
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@bp.route('/<int:deferral_id>/freeze', methods=['POST'])
def freeze_deferral(deferral_id):
    """Freeze deferral"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        deferral_service = DeferralService()
        
        freeze_code = request.json.get('freeze_code')
        reason = request.json.get('reason', '')
        
        result = deferral_service.freeze_deferral(
            deferral_id=deferral_id,
            user_id=session['user_id'],
            freeze_code=freeze_code,
            reason=reason
        )
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@bp.route('/<int:deferral_id>/upload', methods=['POST'])
def upload_document(deferral_id):
    """Upload document for deferral"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        # Add authorization check - verify user has access to this deferral
        deferral_service = DeferralService()
        deferral = deferral_service.get_deferral_for_user(
            deferral_id, 
            session['user_id'], 
            session.get('branch_code')
        )
        
        if not deferral:
            return jsonify({'error': 'Deferral not found or access denied'}), 403
        
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        result = deferral_service.upload_document(
            deferral_id=deferral_id,
            user_id=session['user_id'],
            file=file
        )
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@bp.route('/<int:deferral_id>/download/<int:attachment_id>')
def download_document(deferral_id, attachment_id):
    """Download document attachment"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))
    
    try:
        # First verify user has access to the deferral
        deferral_service = DeferralService()
        deferral = deferral_service.get_deferral_for_user(
            deferral_id, 
            session['user_id'], 
            session.get('branch_code')
        )
        
        if not deferral:
            flash('Deferral not found or access denied', 'error')
            return redirect(url_for('deferral.list_deferrals'))
        
        # Get the attachment
        attachment = DeferalAttachment.query.filter_by(
            id=attachment_id, 
            deferal_id=deferral_id
        ).first()
        
        if not attachment:
            flash('Attachment not found', 'error')
            return redirect(url_for('deferral.view_deferral', deferral_id=deferral_id))
        
        # Validate file path is within upload folder for security
        from flask import current_app
        import os.path
        upload_folder = os.path.realpath(current_app.config.get('UPLOAD_FOLDER', 'instance/uploads'))
        file_path = os.path.realpath(attachment.file_path)
        
        # Ensure the file path is within the upload directory using robust path validation
        try:
            common_path = os.path.commonpath([upload_folder, file_path])
            if not os.path.samefile(common_path, upload_folder):
                flash('Invalid file path', 'error')
                return redirect(url_for('deferral.view_deferral', deferral_id=deferral_id))
        except (ValueError, OSError):
            flash('Invalid file path', 'error')
            return redirect(url_for('deferral.view_deferral', deferral_id=deferral_id))
        
        # Check if file exists
        if not os.path.exists(attachment.file_path):
            flash('File not found on server', 'error')
            return redirect(url_for('deferral.view_deferral', deferral_id=deferral_id))
        
        # Create audit log
        deferral_service = DeferralService()
        deferral_service._create_audit_log(
            user_id=session['user_id'],
            action='DOWNLOAD_DOCUMENT',
            entity_type='Deferal',
            entity_id=deferral_id,
            details=json.dumps({'filename': attachment.file_name})
        )
        
        # Serve the file
        return send_file(
            attachment.file_path,
            as_attachment=True,
            download_name=attachment.file_name
        )
        
    except Exception as e:
        flash(f'Error downloading file: {str(e)}', 'error')
        return redirect(url_for('deferral.view_deferral', deferral_id=deferral_id))

@bp.route('/api/aging-buckets')
def aging_buckets_api():
    """API for aging buckets data"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    deferral_service = DeferralService()
    
    aging_data = deferral_service.get_aging_buckets(
        user_id=session['user_id'],
        branch_code=session.get('branch_code')
    )
    
    return jsonify(aging_data)
