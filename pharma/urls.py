from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='index'),

    # Dealer
    path('dealerform/', views.dealerform, name="dealerform"),
    path('dealerforminsert/', views.dealerforminsert, name="dealerforminsert"),
    path('dealerformupdate/<int:foo>/', views.dealerformupdate, name="dealerformupdate"),
    path('dealerformview/<int:foo>/', views.dealerformview, name="dealerformview"),
    path('dealerformdelete/<int:foo>/', views.dealerformdelete, name="dealerformdelete"),
    path('dealertable/', views.dealertable, name='dealertable'),
    path('dealertable/export/', views.dealertable_export, name='dealertable_export'),

    # Medicine
    path('medform/', views.medform, name="medform"),
    path('medforminsert/', views.medforminsert, name="medforminsert"),
    path('medformupdate/<int:foo>/', views.medformupdate, name="medformupdate"),
    path('medformview/<int:foo>/', views.medformview, name="medformview"),
    path('medformdelete/<int:foo>/', views.medformdelete, name="medformdelete"),
    path('medtable/', views.medtable, name='medtable'),
    path('medtable/export/', views.medtable_export, name='medtable_export'),
    path('medimport/', views.medimportform, name='medimportform'),
    path('medimport/template/', views.medimport_template, name='medimport_template'),

    # ✅ Added this line:
    path('medformview2/', views.medformview2, name='medformview2'),

    # Stock In (restock from dealer)
    path('stockinform/', views.stockinform, name='stockinform'),
    path('stockininsert/', views.stockininsert, name='stockininsert'),
    path('stockintable/', views.stockintable, name='stockintable'),

    # Staff (Employee)
    path('empform/', views.empform, name="empform"),
    path('empforminsert/', views.empforminsert, name="empforminsert"),
    path('empformupdate/<int:foo>/', views.empformupdate, name="empformupdate"),
    path('empformview/<int:foo>/', views.empformview, name="empformview"),
    path('empformtoggle/<int:foo>/', views.empformtoggle, name="empformtoggle"),
    path('emptable/', views.emptable, name='emptable'),

    # Audit Log
    path('auditlogtable/', views.auditlogtable, name='auditlogtable'),

    # Customer
    path('custform/', views.custform, name="custform"),
    path('custforminsert/', views.custforminsert, name="custforminsert"),
    path('custformupdate/<int:foo>/', views.custformupdate, name="custformupdate"),
    path('custformview/<int:foo>/', views.custformview, name="custformview"),
    path('custformdelete/<int:foo>/', views.custformdelete, name="custformdelete"),
    path('custtable/', views.custtable, name='custtable'),
    path('custtable/export/', views.custtable_export, name='custtable_export'),

    # Purchase
    path('purchaseform/', views.purchaseform, name="purchaseform"),
    path('customerlookup/', views.customer_lookup, name="customer_lookup"),
    path('purchaseforminsert/', views.purchaseforminsert, name="purchaseforminsert"),
    path('purchaseformupdate/<int:foo>/', views.purchaseformupdate, name="purchaseformupdate"),
    path('purchaseformview/<int:foo>/', views.purchaseformview, name="purchaseformview"),
    path('purchaseformdelete/<int:foo>/', views.purchaseformdelete, name="purchaseformdelete"),
    path('purchaseformreturn/<int:foo>/', views.purchaseformreturn, name="purchaseformreturn"),
    path('purchaseinvoice/<int:foo>/', views.purchaseinvoice, name="purchaseinvoice"),
    path('purchasetable/', views.purchasetable, name='purchasetable'),
    path('purchasetable/export/', views.purchasetable_export, name='purchasetable_export'),
]
