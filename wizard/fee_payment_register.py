from odoo import models, fields, api, _


class FeePaymentRegister(models.TransientModel):
    """Fee Payment Register - Transient model for payment creation"""
    _name = 'fee.payment.register'
    _description = 'Fee Payment Register'

    student_fees_id = fields.Many2one('student.fees', string='Student Fee', required=True)
    amount = fields.Float(string='Payment Amount', required=True)
    payment_date = fields.Date(string='Payment Date', default=fields.Date.today, required=True)
    communication = fields.Char(string='Memo')
    
    def action_create_payments(self):
        payment_vals = {
            'student_fees_id': self.student_fees_id.id,
            'amount': self.amount,
            'payment_date': self.payment_date,
            'payment_method': 'bank_transfer',
            'reference': self.communication,
        }
        payment = self.env['fee.payment'].create(payment_vals)
        payment.action_confirm()
        
        return {'type': 'ir.actions.act_window_close'}