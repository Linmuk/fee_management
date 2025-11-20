# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class StudentFee(models.Model):
    """Student Fees - Main fee record with tax and payment tracking"""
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
        tracking=True
    )
    
    student_id = fields.Many2one(
        'school.student',
        string='Student',
        required=True,
        tracking=True
    )
    
    student_name = fields.Char(
        related='student_id.name',
        string='Student Name',
        store=True,
        readonly=True
    )
    
    registration_number = fields.Char(
        related='student_id.registration_number',
        string='Registration Number',
        store=True,
        readonly=True
    )
    
    school_id = fields.Many2one(
        related='student_id.school_id',
        string='School',
        store=True,
        readonly=True
    )
    
    current_class_id = fields.Many2one(
        related='student_id.class_id',
        string='Current Class',
        store=True,
        readonly=True
    )

    # =====================
    # Fee Items
    # =====================
    fee_line_ids = fields.One2many(
        'student.fees.line',
        'student_fees_id',
        string='Fee Items',
        copy=True
    )

    # =====================
    # Amounts (Tax Calculations)
    # =====================
    amount_untaxed = fields.Float(
        string='Untaxed Amount',
        compute='_compute_amounts',
        store=True
    )
    
    amount_tax = fields.Float(
        string='Taxes',
        compute='_compute_amounts',
        store=True
    )
    
    amount_total = fields.Float(
        string='Total Amount',
        compute='_compute_amounts',
        store=True
    )

    # =====================
    # Payment Information
    # =====================
    paid_amount = fields.Float(
        string='Paid Amount',
        compute='_compute_payment_amounts',
        store=True
    )
    
    amount_residual = fields.Float(
        string='Amount Due',
        compute='_compute_payment_amounts',
        store=True
    )
    
    payment_state = fields.Selection([
        ('not_paid', 'Not Paid'),
        ('partial', 'Partially Paid'),
        ('paid', 'Fully Paid'),
    ], string='Payment Status', compute='_compute_payment_state', store=True)

    payment_ids = fields.One2many(
        'fee.payment',
        'student_fees_id',
        string='Payments',
        readonly=True
    )

    # =====================
    # Dates & Status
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
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)

    # =====================
    # Accounting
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
        """Generate fee reference number"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('student.fees') or 'New'
        return super().create(vals_list)

    # =====================
    # Compute Methods
    # =====================
    @api.depends('fee_line_ids.amount_untaxed', 'fee_line_ids.amount_tax')
    def _compute_amounts(self):
        """Compute total amounts including taxes"""
        for record in self:
            record.amount_untaxed = sum(line.amount_untaxed for line in record.fee_line_ids)
            record.amount_tax = sum(line.amount_tax for line in record.fee_line_ids)
            record.amount_total = record.amount_untaxed + record.amount_tax

    @api.depends('payment_ids.amount', 'payment_ids.state', 'amount_total')
    def _compute_payment_amounts(self):
        """Compute paid amount and residual"""
        for record in self:
            record.paid_amount = sum(
                p.amount for p in record.payment_ids 
                if p.state == 'confirmed'
            )
            record.amount_residual = record.amount_total - record.paid_amount

    @api.depends('amount_residual', 'paid_amount', 'amount_total')
    def _compute_payment_state(self):
        """Determine payment state"""
        for record in self:
            if record.amount_residual <= 0:
                record.payment_state = 'paid'
            elif record.paid_amount > 0:
                record.payment_state = 'partial'
            else:
                record.payment_state = 'not_paid'

    # =====================
    # Actions
    # =====================
    def action_confirm(self):
        """Confirm fee and create invoice"""
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_('Only draft fees can be confirmed'))
            record.write({'state': 'confirmed'})
            record._create_invoice()
            record.message_post(body=_('Fee confirmed'), subject=_('Fee Confirmed'))

    def action_cancel(self):
        """Cancel fee"""
        for record in self:
            if record.state == 'cancelled':
                raise ValidationError(_('Fee already cancelled'))
            record.write({'state': 'cancelled'})
            record.message_post(body=_('Fee cancelled'), subject=_('Fee Cancelled'))

    def action_create_payment(self):
        """Open payment wizard"""
        self.ensure_one()
        if self.amount_residual <= 0:
            raise ValidationError(_('No balance to pay'))
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Register Payment'),
            'res_model': 'fee.payment.register',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_student_fees_id': self.id,
                'default_amount': self.amount_residual,
            }
        }

    def _create_invoice(self):
        """Create accounting invoice"""
        for record in self:
            if record.invoice_id:
                continue
            
            journal = self.env['account.journal'].search(
                [('type', '=', 'sale')],
                limit=1
            )
            if not journal:
                raise ValidationError(_('No sales journal found'))
            
            partner_id = record._get_or_create_partner()
            
            invoice_lines = []
            for line in record.fee_line_ids:
                invoice_lines.append((0, 0, {
                    'product_id': line.product_id.id,
                    'name': line.description or line.product_id.name,
                    'quantity': line.quantity,
                    'price_unit': line.unit_price,
                    'tax_ids': [(6, 0, line.tax_id.ids)],
                }))
            
            invoice = self.env['account.move'].create({
                'move_type': 'out_invoice',
                'partner_id': partner_id,
                'invoice_date': record.fee_date,
                'journal_id': journal.id,
                'invoice_line_ids': invoice_lines,
                'ref': f'Student Fee - {record.name}',
            })
            
            invoice.action_post()
            record.invoice_id = invoice.id
            record.message_post(
                body=_('Invoice %s created') % invoice.name,
                subject=_('Invoice Created')
            )

    def _get_or_create_partner(self):
        """Get or create partner for student"""
        self.ensure_one()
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


class StudentFeesLine(models.Model):
    """Fee Line Items with tax support"""
    _name = 'student.fees.line'
    _description = 'Student Fees Line'
    _rec_name = 'product_id'

    student_fees_id = fields.Many2one(
        'student.fees',
        string='Fee Record',
        required=True,
        ondelete='cascade'
    )
    
    product_template_id = fields.Many2one(
        'product.template',
        string='Service',
        required=True,
        domain="[('type', '=', 'service')]"
    )
    
    product_id = fields.Many2one(
        'product.product',
        string='Product Variant',
        compute='_compute_product_id',
        store=True
    )
    
    description = fields.Text(string='Description')
    
    quantity = fields.Float(string='Quantity', default=1.0)
    
    unit_price = fields.Float(string='Unit Price')
    
    tax_id = fields.Many2many(
        'account.tax',
        string='Taxes'
    )

    # =====================
    # Amounts (with Tax)
    # =====================
    amount_untaxed = fields.Float(
        string='Untaxed',
        compute='_compute_line_amounts',
        store=True
    )
    
    amount_tax = fields.Float(
        string='Tax',
        compute='_compute_line_amounts',
        store=True
    )
    
    amount_total = fields.Float(
        string='Total',
        compute='_compute_line_amounts',
        store=True
    )

    # Related fields
    student_id = fields.Many2one(
        related='student_fees_id.student_id',
        store=True,
        readonly=True
    )

    @api.onchange('product_template_id')
    def _onchange_product_template(self):
        """Auto-populate price from service"""
        if self.product_template_id:
            self.unit_price = self.product_template_id.list_price
            if not self.description:
                self.description = self.product_template_id.name

    @api.depends('product_template_id')
    def _compute_product_id(self):
        """Get first product variant"""
        for line in self:
            if (line.product_template_id and 
                line.product_template_id.product_variant_ids):
                line.product_id = line.product_template_id.product_variant_ids[0]
            else:
                line.product_id = False

    @api.depends('quantity', 'unit_price', 'tax_id')
    def _compute_line_amounts(self):
        """Compute line amounts with tax"""
        for line in self:
            price_untaxed = line.quantity * line.unit_price
            
            if line.tax_id:
                tax_result = line.tax_id.compute_all(
                    price_unit=line.unit_price,
                    quantity=line.quantity
                )
                line.amount_untaxed = tax_result['total_excluded']
                line.amount_tax = tax_result['total_included'] - tax_result['total_excluded']
                line.amount_total = tax_result['total_included']
            else:
                line.amount_untaxed = price_untaxed
                line.amount_tax = 0
                line.amount_total = price_untaxed


class FeePayment(models.Model):
    """Fee Payment - Payment transaction record"""
    _name = 'fee.payment'
    _description = 'Fee Payment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'
    _order = 'payment_date desc, name desc'

    name = fields.Char(
        string='Payment Reference',
        readonly=True,
        copy=False,
        tracking=True
    )
    
    student_fees_id = fields.Many2one(
        'student.fees',
        string='Fee Record',
        required=True,
        ondelete='cascade'
    )
    
    student_id = fields.Many2one(
        related='student_fees_id.student_id',
        string='Student',
        store=True,
        readonly=True
    )
    
    amount = fields.Float(
        string='Amount',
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
        ('card', 'Card'),
    ], string='Payment Method', required=True, tracking=True)
    
    reference = fields.Char(
        string='Reference/Transaction ID',
        tracking=True
    )
    
    notes = fields.Text(string='Notes')
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)
    
    account_payment_id = fields.Many2one(
        'account.payment',
        string='Account Payment',
        readonly=True
    )

    active = fields.Boolean(default=True)

    @api.model_create_multi
    def create(self, vals_list):
        """Generate payment reference"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('fee.payment') or 'New'
        return super().create(vals_list)

    def action_confirm(self):
        """Confirm payment and create accounting entry"""
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_('Only draft payments can be confirmed'))
            
            record.write({'state': 'confirmed'})
            record._create_account_payment()
            record.student_fees_id._compute_payment_amounts()
            
            record.message_post(
                body=_('Payment confirmed: %s') % record.amount,
                subject=_('Payment Confirmed')
            )

    def action_cancel(self):
        """Cancel payment"""
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_('Only draft payments can be cancelled'))
            
            record.write({'state': 'cancelled'})
            record.message_post(body=_('Payment cancelled'), subject=_('Payment Cancelled'))

    def _create_account_payment(self):
        """Create accounting payment entry"""
        for record in self:
            if not record.student_fees_id.invoice_id:
                return
            
            journal = self._get_payment_journal()
            if not journal:
                raise ValidationError(_('No payment journal found'))
            
            payment = self.env['account.payment'].create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': record.student_fees_id.invoice_id.partner_id.id,
                'amount': record.amount,
                'journal_id': journal.id,
                'date': record.payment_date,
                'ref': f'Fee Payment - {record.name}',
            })
            
            payment.action_post()
            record.account_payment_id = payment.id
            
            # Attempt reconciliation
            try:
                if record.student_fees_id.invoice_id.state == 'posted' and payment.move_id:
                    payment_lines = payment.move_id.line_ids.filtered(
                        lambda l: l.account_id.account_type == 'asset_receivable'
                    )
                    invoice_lines = record.student_fees_id.invoice_id.line_ids.filtered(
                        lambda l: l.account_id.account_type == 'asset_receivable'
                    )
                    if payment_lines and invoice_lines:
                        (payment_lines + invoice_lines).reconcile()
            except Exception:
                pass  # Non-critical reconciliation

    def _get_payment_journal(self):
        """Get payment journal based on method"""
        if self.payment_method == 'cash':
            return self.env['account.journal'].search(
                [('type', '=', 'cash')], limit=1
            )
        else:
            return self.env['account.journal'].search(
                [('type', '=', 'bank')], limit=1
            )
