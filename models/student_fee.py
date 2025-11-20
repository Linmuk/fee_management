# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class StudentFee(models.Model):
    """Student Fees Model - Manages fee structures and charges for students"""
    _name = 'student.fees'
    _description = 'Student Fees'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'
    _order = 'fee_date desc, name desc'

    # =====================
    # Basic Information
    # =====================
    name = fields.Char(
        string='Fee Reference',
        readonly=True,
        copy=False,
        help='Unique reference number for fee'
    )
    
    student_id = fields.Many2one(
        'school.student',
        string='Student',
        required=True,
        tracking=True,
        help='Select the student for this fee'
    )
    
    # =====================
    # Auto-populated student details
    # =====================
    student_name = fields.Char(
        related='student_id.name',
        string='Student Name',
        store=True
    )
    
    registration_number = fields.Char(
        related='student_id.registration_number',
        string='Registration Number',
        store=True
    )
    
    school_id = fields.Many2one(
        related='student_id.school_id',
        string='School',
        store=True
    )
    
    current_class_id = fields.Many2one(
        related='student_id.class_id',
        string='Current Class',
        store=True
    )
    
    # =====================
    # Fee Structure & Details
    # =====================
    is_new_student = fields.Boolean(
        string='Is New Student',
        default=False,
        tracking=True,
        help='Check if the student is new to include new student fees'
    )
    
    fee_line_ids = fields.One2many(
        'student.fees.line',
        'student_fees_id',
        string='Fee Items',
        copy=True
    )
    
    total_amount = fields.Float(
        string='Total Amount',
        compute='_compute_total_amount',
        store=True
    )
    
    paid_amount = fields.Float(
        string='Paid Amount',
        compute='_compute_paid_amount',
        store=True
    )
    
    balance_amount = fields.Float(
        string='Balance Amount',
        compute='_compute_balance_amount',
        store=True
    )
    
    # =====================
    # Tax Calculation
    # =====================
    tax_id = fields.Many2one(
        'account.tax',
        string='Tax',
        tracking=True,
        help='Select tax to be applied on fees'
    )
    
    tax_amount = fields.Float(
        string='Tax Amount',
        compute='_compute_tax_amount',
        store=True,
        tracking=True
    )
    
    total_with_tax = fields.Float(
        string='Total with Tax',
        compute='_compute_total_with_tax',
        store=True
    )
    
    # =====================
    # Dates and Status
    # =====================
    fee_date = fields.Date(
        string='Fee Date',
        default=fields.Date.today,
        required=True,
        tracking=True
    )
    
    due_date = fields.Date(
        string='Due Date',
        tracking=True
    )
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('partial', 'Partially Paid'),
        ('paid', 'Fully Paid'),
        ('overdue', 'Overdue'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    
    # =====================
    # Payment Tracking
    # =====================
    payment_ids = fields.One2many(
        'fee.payment',
        'student_fees_id',
        string='Payments'
    )
    
    # =====================
    # Accounting Integration
    # =====================
    invoice_id = fields.Many2one(
        'account.move',
        string='Invoice',
        readonly=True,
        copy=False
    )
    
    active = fields.Boolean(default=True)

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to generate sequence and post message"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('student.fees') or 'New'
        
        records = super().create(vals_list)
        for record in records:
            record.message_post(
                body=f"Fee record created for {record.student_name}",
                subject="Fee Created"
            )
        return records

    # =====================
    # Compute Methods
    # =====================
    @api.depends('fee_line_ids.amount')
    def _compute_total_amount(self):
        """Compute total amount from fee line items"""
        for record in self:
            record.total_amount = sum(line.amount for line in record.fee_line_ids)

    @api.depends('payment_ids.amount', 'payment_ids.state')
    def _compute_paid_amount(self):
        """Compute total paid amount from confirmed or completed payments"""
        for record in self:
            record.paid_amount = sum(
                payment.amount for payment in record.payment_ids 
                if payment.state in ['confirmed', 'paid', 'partial']
            )

    @api.depends('total_amount', 'paid_amount')
    def _compute_balance_amount(self):
        """Compute remaining balance"""
        for record in self:
            record.balance_amount = record.total_amount - record.paid_amount

    @api.depends('total_amount', 'tax_id', 'state')
    def _compute_tax_amount(self):
        """Compute tax amount - only for draft fees"""
        for record in self:
            if record.state == 'draft' and record.tax_id:
                tax_amount = record.total_amount * (record.tax_id.amount / 100)
                record.tax_amount = tax_amount
            else:
                record.tax_amount = 0

    @api.depends('total_amount', 'tax_amount')
    def _compute_total_with_tax(self):
        """Compute total amount including tax"""
        for record in self:
            record.total_with_tax = record.total_amount + record.tax_amount

    # =====================
    # Onchange Methods
    # =====================
    @api.onchange('student_id')
    def _onchange_student_id(self):
        """Auto-populate student details and suggest fee structure"""
        if not self.student_id:
            return
        
        # Auto-populate related fields (handled by related fields)
        # Reset fee lines when student changes
        self.fee_line_ids = [(5, 0, 0)]

    # =====================
    # Action Methods
    # =====================
    def action_confirm(self):
        """Confirm fee and create invoice"""
        for record in self:
            if record.state != 'draft':
                raise ValidationError(f"Only draft fees can be confirmed. Current state: {record.state}")
            record.write({'state': 'confirmed'})
            record._create_invoice()
            record.message_post(body="Fee confirmed", subject="Fee Confirmed")

    def action_cancel(self):
        """Cancel fee record"""
        for record in self:
            if record.state in ['paid', 'cancelled']:
                raise ValidationError(f"Cannot cancel fee in state: {record.state}")
            record.write({'state': 'cancelled'})
            record.message_post(body="Fee cancelled", subject="Fee Cancelled")

    def action_reset_to_draft(self):
        """Reset fee to draft state for tax adjustment"""
        for record in self:
            if record.state == 'draft':
                raise ValidationError("Fee is already in draft state")
            if record.state in ['paid', 'partial']:
                raise ValidationError("Cannot reset a fee that has payments. Please cancel those payments first.")
            record.write({'state': 'draft', 'tax_amount': 0})
            record.message_post(body="Fee reset to draft for tax adjustment", subject="Reset to Draft")

    def action_create_payment(self):
        """Open payment creation wizard - simplified version"""
        self.ensure_one()
        if self.balance_amount <= 0:
            raise ValidationError("No balance remaining to pay")
        
        # Create draft payment and open it for editing
        payment = self.env['fee.payment'].create({
            'student_fees_id': self.id,
            'amount': self.balance_amount,
            'payment_date': fields.Date.today(),
            'payment_method': 'bank_transfer',
            'state': 'draft',
        })
        
        return {
            'type': 'ir.actions.act_window',
            'name': 'Create Payment',
            'res_model': 'fee.payment',
            'view_mode': 'form',
            'res_id': payment.id,
            'target': 'new',
            'views': [(False, 'form')],
        }

    def _create_invoice(self):
        """Create accounting invoice for the fee"""
        for record in self:
            if record.invoice_id:
                continue
            
            # Get or create journal
            journal = self.env['account.journal'].search(
                [('type', '=', 'sale')],
                limit=1
            )
            if not journal:
                raise ValidationError("No sales journal found. Please configure accounting settings.")
            
            # Get or create student as partner
            partner_id = record._get_or_create_student_partner()
            
            # Create invoice lines
            invoice_lines = [(0, 0, {
                'product_id': line.product_template_id.product_variant_ids[0].id if line.product_template_id.product_variant_ids else False,
                'name': line.description or line.product_template_id.name,
                'quantity': line.quantity,
                'price_unit': line.unit_price,
                'tax_ids': [(6, 0, record.tax_id.ids)] if record.tax_id else [],
            }) for line in record.fee_line_ids]
            
            invoice_vals = {
                'move_type': 'out_invoice',
                'partner_id': partner_id,
                'invoice_date': record.fee_date,
                'journal_id': journal.id,
                'invoice_line_ids': invoice_lines,
                'ref': f'Student Fee - {record.name}',
            }
            
            invoice = self.env['account.move'].create(invoice_vals)
            invoice.action_post()
            record.invoice_id = invoice.id
            record.message_post(body=f"Invoice {invoice.name} created with tax", subject="Invoice Created")

    def _get_or_create_student_partner(self):
        """Get or create partner for student"""
        self.ensure_one()
        # Try to find existing partner
        partner = self.env['res.partner'].search([
            ('name', '=', self.student_name)
        ], limit=1)
        
        if not partner:
            partner = self.env['res.partner'].create({
                'name': self.student_name,
                'is_company': False,
                'customer_rank': 1,
                'ref': self.registration_number,
            })
        return partner.id

    @api.model
    def _update_overdue_fees(self):
        """Cron job to update overdue fees"""
        today = fields.Date.today()
        overdue_fees = self.search([
            ('due_date', '<', today),
            ('state', 'in', ['confirmed', 'partial']),
            ('balance_amount', '>', 0)
        ])
        overdue_fees.write({'state': 'overdue'})


class StudentFeesLine(models.Model):
    """Fee Line Items - Individual fee components"""
    _name = 'student.fees.line'
    _description = 'Student Fees Line'
    _rec_name = 'product_id'

    student_fees_id = fields.Many2one(
        'student.fees',
        string='Student Fees',
        required=True,
        ondelete='cascade'
    )
    
    # Fetch from product.template and filter for services only
    product_template_id = fields.Many2one(
        'product.template',
        string='Service/Fee Item',
        required=True,
        domain="[('type', '=', 'service')]",
        help='Select a service from the inventory module'
    )
    
    product_id = fields.Many2one(
        'product.product',
        string='Fee Item (Product Variant)',
        compute='_compute_product_id',
        store=True,
        help='Auto-populated from selected service template'
    )
    
    description = fields.Text(
        string='Description',
        help='Fee item description'
    )
    
    quantity = fields.Float(
        string='Quantity',
        default=1.0
    )
    
    unit_price = fields.Float(
        string='Unit Price',
        help='Price for this service/fee item'
    )
    
    amount = fields.Float(
        string='Amount',
        compute='_compute_amount',
        store=True
    )
    
    is_mandatory = fields.Boolean(
        string='Mandatory',
        default=True
    )
    
    # Related fields
    student_id = fields.Many2one(
        related='student_fees_id.student_id',
        store=True
    )
    
    school_id = fields.Many2one(
        related='student_fees_id.school_id',
        store=True
    )

    @api.onchange('product_template_id')
    def _onchange_product_template_id(self):
        """Auto-populate price from product template"""
        if self.product_template_id:
            # Get the default price from the product template
            self.unit_price = self.product_template_id.list_price
            # If no description is set, use product name
            if not self.description:
                self.description = self.product_template_id.name

    @api.depends('product_template_id')
    def _compute_product_id(self):
        """Get the first product variant from template"""
        for line in self:
            if line.product_template_id and line.product_template_id.product_variant_ids:
                line.product_id = line.product_template_id.product_variant_ids[0]
            else:
                line.product_id = False

    @api.depends('quantity', 'unit_price')
    def _compute_amount(self):
        """Compute line amount"""
        for line in self:
            line.amount = line.quantity * line.unit_price


class FeePayment(models.Model):
    """Fee Payment - Records payment transactions for student fees"""
    _name = 'fee.payment'
    _description = 'Fee Payment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'
    _order = 'payment_date desc, name desc'

    name = fields.Char(
        string='Payment Reference',
        readonly=True,
        copy=False
    )
    
    student_fees_id = fields.Many2one(
        'student.fees',
        string='Student Fees',
        required=True,
        ondelete='cascade'
    )
    
    student_id = fields.Many2one(
        related='student_fees_id.student_id',
        string='Student',
        store=True
    )
    
    # =====================
    # Payment Details
    # =====================
    amount = fields.Float(
        string='Payment Amount',
        required=True,
        tracking=True
    )
    
    payment_date = fields.Date(
        string='Payment Date',
        default=fields.Date.today,
        required=True,
        tracking=True
    )
    
    payment_method = fields.Selection([
        ('cash', 'Cash'),
        ('bank_transfer', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('mobile_money', 'Mobile Money'),
        ('card', 'Card')
    ], string='Payment Method', required=True, tracking=True)
    
    reference = fields.Char(
        string='Reference/Transaction ID',
        tracking=True
    )
    
    notes = fields.Text(string='Notes')
    
    # =====================
    # Status & Accounting
    # =====================
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('paid', 'Paid'),
        ('partial', 'Partial'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    
    account_payment_id = fields.Many2one(
        'account.payment',
        string='Account Payment',
        readonly=True
    )
    
    active = fields.Boolean(default=True)

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to generate sequence"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('fee.payment') or 'New'
        return super().create(vals_list)

    # =====================
    # Action Methods
    # =====================
    def action_confirm(self):
        """Confirm payment and create accounting entry"""
        for record in self:
            if record.state != 'draft':
                raise ValidationError("Only draft payments can be confirmed")
            
            # Create the accounting payment first
            record._create_account_payment()
            
            # Now update the payment state to confirmed
            record.write({'state': 'confirmed'})
            
            # Recompute fee amounts with the new payment included
            record.student_fees_id._compute_paid_amount()
            record.student_fees_id._compute_balance_amount()
            
            # Now determine the fee state based on updated balances
            fee = record.student_fees_id
            if fee.balance_amount <= 0:
                fee.write({'state': 'paid'})
                record.write({'state': 'paid'})
                record.message_post(body="Fee fully paid", subject="Fee Paid")
            elif fee.paid_amount > 0:
                fee.write({'state': 'partial'})
                record.write({'state': 'partial'})
                record.message_post(body="Partial payment received", subject="Payment Confirmed")
            else:
                record.message_post(body="Payment confirmed", subject="Payment Confirmed")

    def action_cancel(self):
        """Cancel payment"""
        for record in self:
            if record.state != 'draft':
                raise ValidationError("Only draft payments can be cancelled")
            
            record.write({'state': 'cancelled'})
            record.message_post(body="Payment cancelled", subject="Payment Cancelled")

    def _create_account_payment(self):
        """Create accounting payment entry"""
        for record in self:
            if not record.student_fees_id.invoice_id:
                return
            
            journal = self._get_payment_journal()
            if not journal:
                raise ValidationError("No payment journal configured for this method")
            
            payment_ref = f'Fee Payment - {record.name}'
            if record.reference:
                payment_ref += f' - Ref: {record.reference}'
            
            payment_vals = {
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': record.student_fees_id.invoice_id.partner_id.id,
                'amount': record.amount,
                'journal_id': journal.id,
                'date': record.payment_date,
                'memo': payment_ref,
            }
            
            payment = self.env['account.payment'].create(payment_vals)
            payment.action_post()
            record.account_payment_id = payment.id
            
            # Reconcile with invoice if in posted state
            if record.student_fees_id.invoice_id.state == 'posted' and payment.move_id:
                try:
                    payment_lines = payment.move_id.line_ids.filtered(
                        lambda l: l.account_id.account_type == 'asset_receivable'
                    )
                    invoice_lines = record.student_fees_id.invoice_id.line_ids.filtered(
                        lambda l: l.account_id.account_type == 'asset_receivable'
                    )
                    if payment_lines and invoice_lines:
                        (payment_lines + invoice_lines).reconcile()
                except Exception as e:
                    # Log reconciliation errors but don't fail
                    record.message_post(body=f"Reconciliation note: {str(e)}", subject="Reconciliation Info")

    def _get_payment_journal(self):
        """Get appropriate payment journal based on payment method"""
        if self.payment_method == 'cash':
            journal = self.env['account.journal'].search(
                [('type', '=', 'cash')],
                limit=1
            )
        else:
            journal = self.env['account.journal'].search(
                [('type', '=', 'bank')],
                limit=1
            )
        return journal



