# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class FeePaymentRegister(models.TransientModel):
    """Quick payment registration wizard"""
    _name = 'fee.payment.register'
    _description = 'Fee Payment Register'

    student_fees_id = fields.Many2one(
        'student.fees',
        string='Fee Record',
        required=True
    )
    
    student_id = fields.Many2one(
        related='student_fees_id.student_id',
        string='Student',
        readonly=True
    )
    
    amount_total = fields.Float(
        related='student_fees_id.amount_total',
        string='Total Amount',
        readonly=True
    )
    
    paid_amount = fields.Float(
        related='student_fees_id.paid_amount',
        string='Paid Amount',
        readonly=True
    )
    
    amount_residual = fields.Float(
        related='student_fees_id.amount_residual',
        string='Amount Due',
        readonly=True
    )
    
    amount = fields.Float(
        string='Payment Amount',
        required=True,
        help='Amount being paid'
    )
    
    payment_date = fields.Date(
        string='Payment Date',
        default=fields.Date.today,
        required=True
    )
    
    payment_method = fields.Selection([
        ('cash', 'Cash'),
        ('bank_transfer', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('mobile_money', 'Mobile Money'),
        ('card', 'Card'),
    ], string='Payment Method', required=True, default='cash')
    
    reference = fields.Char(
        string='Reference/Transaction ID',
        help='Transaction ID for bank transfers or cheque number'
    )
    
    notes = fields.Text(
        string='Notes',
        placeholder='Add any notes about this payment...'
    )

    @api.onchange('student_fees_id')
    def _onchange_fee(self):
        """Auto-fill amount due"""
        if self.student_fees_id:
            self.amount = self.student_fees_id.amount_residual

    def action_create_payments(self):
        """Create payment and update fee status"""
        self.ensure_one()
        
        if self.amount <= 0:
            raise ValidationError(_('Payment amount must be greater than 0'))
        
        if self.amount > self.student_fees_id.amount_residual:
            raise ValidationError(
                _('Payment amount cannot exceed outstanding balance')
            )
        
        # Create payment
        payment = self.env['fee.payment'].create({
            'student_fees_id': self.student_fees_id.id,
            'amount': self.amount,
            'payment_date': self.payment_date,
            'payment_method': self.payment_method,
            'reference': self.reference,
            'notes': self.notes,
        })
        
        # Confirm payment
        payment.action_confirm()
        
        # Show confirmation
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Payment Created'),
                'message': _('Payment of %s registered successfully') % self.amount,
                'sticky': False,
            }
        }
