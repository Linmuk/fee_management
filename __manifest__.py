# -*- coding: utf-8 -*-
{
    'name': 'Fee Management',
    'version': '18.0.1.0.0',
    'license': 'LGPL-3',
    'category': 'Education',
    'summary': 'Comprehensive fee management for schools',
    'description': """
Comprehensive Fee Management
============================
* Student fee tracking and management
* Multiple payment methods support
* Automatic invoice generation
* Payment reconciliation with accounting
* Fee status tracking (Draft, Confirmed, Partial, Paid, Overdue)
* Integration with school management
* Cron job for overdue fee tracking
    """,
    'author': 'Your Company',
    'depends': ['base', 'school_management', 'product', 'account', 'mail'],
    'external_dependencies': {'python': []},
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'data/cron.xml',
        'views/student_fee_views.xml',
        'views/fee_menu.xml',
        'wizard/fee_payment_register_views.xml',
    ],
    'sequence': 10,
    'installable': True,
    'auto_install': False,
    'application': True,
}