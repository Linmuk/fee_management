# Fee Management Module for Odoo 18

Professional invoice-style student fee management system for Odoo 18 with complete payment tracking, tax integration, and accounting workflows.

## Features

### 📋 Fee Management
- Create and manage student fees with itemized line items
- Support for multiple fee items per student
- Auto-population of student details (name, registration, class)
- Flexible due date tracking
- State-based workflow (Draft → Confirmed → Paid/Partial)

### 💳 Payment Processing
- Create and track multiple payments per fee
- Support multiple payment methods (Cash, Bank Transfer, Cheque, Mobile Money, Card)
- Real-time balance calculations
- Payment history with transaction details
- Automatic state updates based on payment amount

### 📊 Financial Tracking
- Automatic invoice creation and posting
- Real-time paid and outstanding balance calculations
- Total amount, paid amount, and balance display
- Outstanding credits section (invoice-style)
- Payment summary and history tabs

### 🎨 Visual Status Indicators
- Green ribbon for fully paid fees
- Blue ribbon for partially paid fees
- Color-coded payment status decorations
- Professional invoice-style layout

### 💰 Tax Integration
- Tax selection in draft state
- Automatic tax calculation
- Tax amount display before confirmation
- Tax included in invoices and accounting entries
- Reset to draft option to adjust tax before confirmation

### 📝 Audit Trail
- Complete activity logging with mail thread
- Message posting for all state changes
- Full payment history tracking
- Automatic invoice reference linking

### 🔧 Accounting Integration
- Automatic accounting journal posting
- Invoice reconciliation with payments
- Multi-currency support
- Proper GL account mapping

## Installation

1. Clone the repository to your Odoo addons directory:
```bash
git clone https://github.com/yourusername/fee_management.git /path/to/odoo/addons/fee_management
```

2. Update the module list in Odoo:
- Go to Apps → Update Apps List

3. Install the module:
- Search for "Fee Management"
- Click Install

## Dependencies

- Odoo 18.0
- school_management (for student_id reference)
- product (for service-based fee items)
- account (for invoice and payment functionality)
- mail (for activity tracking)

## Models

### student.fees
Main fee record model with:
- Fields: name, student_id, fee_date, due_date, state, tax_id
- Computed fields: total_amount, paid_amount, balance_amount, tax_amount, total_with_tax
- Relations: One2many to student.fees.line, fee.payment, account.move

### student.fees.line
Fee line items model:
- Fields: product_template_id, description, quantity, unit_price
- Computed: amount (quantity × unit_price)
- Relations: Many2one to student.fees

### fee.payment
Payment transaction model:
- Fields: name, amount, payment_date, payment_method, reference
- Supports states: draft, confirmed, paid, partial, cancelled
- Auto-creates accounting entries and reconciles invoices

### fee.payment.register
Transient wizard for quick payment entry

## Usage

### Creating a Fee
1. Navigate to Fee Management → Student Fees → Create
2. Select student and add fee items
3. Review calculated totals
4. Save as Draft

### Adding Tax (Optional)
1. While fee is in Draft state
2. Select a tax from the Tax dropdown
3. Tax amount auto-calculates
4. Review total with tax

### Confirming a Fee
1. Click "Confirm" button
2. Invoice is automatically created
3. Accounting entry is posted
4. Fee state changes to Confirmed
5. Tax is now locked

### Creating Payments
1. Click "Create Payment" button
2. Pre-filled with outstanding balance
3. Adjust amount if partial payment
4. Confirm payment
5. Accounting entry created automatically
6. Fee state updates to Paid or Partial

### Resetting Tax (If Needed)
1. Open confirmed fee
2. Click "Reset to Draft" button
3. Modify tax selection
4. Confirm fee again

## Configuration

### Required Setup
1. Configure Sales Journal in Accounting
2. Set up Tax rates in Accounting
3. Ensure Student Partner accounts exist

### Optional Setup
1. Configure payment journals for each payment method
2. Set up automatic reconciliation rules
3. Configure email templates for notifications

## File Structure

```
fee_management/
├── __init__.py                          # Module init
├── __manifest__.py                      # Module manifest
├── models/
│   ├── __init__.py
│   ├── student_fee.py                   # Main models (StudentFee, StudentFeesLine, FeePayment)
│   └── student_fee_enhanced.py          # Enhanced models (if any)
├── views/
│   ├── student_fee_views.xml            # Forms and list views
│   └── fee_menu.xml                     # Menu configuration
├── wizard/
│   ├── __init__.py
│   ├── fee_payment_register.py          # Payment creation wizard
│   └── fee_payment_register_views.xml   # Wizard views
├── security/
│   └── ir.model.access.csv              # Access control rules
├── data/
│   ├── sequence.xml                     # Auto-increment sequences
│   └── cron.xml                         # Scheduled jobs
├── static/
│   └── src/
│       └── css/
│           └── ribbon.css               # Ribbon styling
└── README.md                            # This file
```

## Key Fields

### Student Fees Model
- **name**: Auto-generated fee reference
- **student_id**: Student being charged
- **fee_date**: Date fee was created
- **due_date**: Payment due date
- **total_amount**: Sum of all fee items
- **tax_id**: Selected tax (draft only)
- **tax_amount**: Calculated tax (draft only)
- **total_with_tax**: Amount including tax (draft only)
- **paid_amount**: Total of confirmed/paid/partial payments
- **balance_amount**: total_amount - paid_amount
- **state**: Draft, Confirmed, Partial, Paid, Overdue, Cancelled
- **payment_ids**: One2many relation to all payments
- **invoice_id**: Link to created invoice

### Fee Payment Model
- **name**: Payment reference
- **student_fees_id**: Link to fee
- **amount**: Payment amount
- **payment_date**: When payment was received
- **payment_method**: Cash, Bank Transfer, Cheque, Mobile Money, Card
- **reference**: Transaction ID or bank reference
- **state**: Draft, Confirmed, Paid, Partial, Cancelled
- **account_payment_id**: Link to accounting payment entry

## State Workflow

### Student Fee States
```
Draft → Confirmed → [Paid or Partial] → Paid
                  ↘ Cancelled
                  ↘ Overdue
```

### Fee Payment States
```
Draft → Confirmed → [Paid or Partial] → Paid
     ↘ Cancelled
```

## Views

### Form Views
- **student.fees.form**: Complete fee record with tabs for items and payments
  - Header: Confirm, Create Payment, Reset to Draft, Cancel buttons
  - Status ribbons: Green (Paid) / Blue (Partial)
  - Sections: Student info, amounts, outstanding credits, fee items, payment history

- **fee.payment.form**: Payment entry form
  - Student and fee info
  - Payment details
  - Confirmation workflow

### List Views
- **student.fees.list**: Color-coded fee list with key information
- **fee.payment.list**: Payment history list

### Search Views
- **student.fees.search**: Filters by status, period, outstanding amount
- **fee.payment.search**: Filters by payment status and method

## Actions & Buttons

### Fee Actions
- `action_confirm()`: Confirm fee and create invoice
- `action_cancel()`: Cancel fee record
- `action_reset_to_draft()`: Reset to draft for tax adjustment
- `action_create_payment()`: Open payment entry wizard

### Payment Actions
- `action_confirm()`: Confirm payment and create accounting entry
- `action_cancel()`: Cancel draft payment

## API Integration

### Creating a Fee Programmatically
```python
fee = self.env['student.fees'].create({
    'student_id': student.id,
    'fee_date': fields.Date.today(),
    'fee_line_ids': [
        (0, 0, {
            'product_template_id': product.id,
            'quantity': 1,
            'unit_price': 5000.0,
        })
    ]
})
fee.action_confirm()
```

### Creating a Payment Programmatically
```python
payment = self.env['fee.payment'].create({
    'student_fees_id': fee.id,
    'amount': 5000.0,
    'payment_date': fields.Date.today(),
    'payment_method': 'bank_transfer',
    'reference': 'BANK-REF-123'
})
payment.action_confirm()
```

## Security

Access rules defined for:
- student.fees: Create, Read, Update, Delete
- student.fees.line: Create, Read, Update, Delete
- fee.payment: Create, Read, Update, Delete
- fee.payment.register: Create, Read, Update, Delete

Configure user groups in Odoo for appropriate access levels.

## Support

For issues, feature requests, or questions, please create an issue in the repository.

## License

[Specify your license here]

## Version History

### v18.0.4.0.0 (Current)
- Complete fee management system
- Payment tracking with multiple states
- Tax integration with auto-calculation
- Outstanding credits display
- Payment history and summary
- Professional UI with ribbons and decorations
- Full accounting integration
- Audit trail and activity logging

## Credits

Developed for Odoo 18.0 (version 18.0-20251021)
