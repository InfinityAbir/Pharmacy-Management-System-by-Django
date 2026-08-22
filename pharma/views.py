import csv
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone

from .models import Dealer, Employee, Customer, Medicine, Purchase, AuditLog, StockIn
from accounts.decorators import admin_required, staff_or_admin_required

User = get_user_model()

LOW_STOCK_THRESHOLD = 10
EXPIRY_SOON_DAYS = 30
PAGE_SIZE = 15


def _to_int(value):
    """Parse a whole-number amount from a form field that may contain a
    decimal string (e.g. a medicine price stored as '3.00') — int() alone
    rejects those with a ValueError, so go through float() first."""
    return int(round(float(value)))


def _paginate(request, queryset, per_page=PAGE_SIZE):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get('page'))


def _sync_customer(fname, lname, phn_no):
    """Keep the customer directory in sync with checkout — walk-in sales
    shouldn't require a separate 'Add Customer' step, and staff can enter
    just the phone number when the shop is busy. Never touches
    address/email, and never blanks out a name already on file."""
    if not phn_no:
        return
    cust, created = Customer.objects.get_or_create(
        phn_no=phn_no, defaults={'fname': fname, 'lname': lname}
    )
    if not created and (fname or lname):
        cust.fname = fname or cust.fname
        cust.lname = lname or cust.lname
        cust.save()


def _csv_response(filename, header, rows):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(header)
    for row in rows:
        writer.writerow(row)
    return response


def medformview2(request):
    return render(request, 'pharma/medformview2.html')


def home(request):
    if not request.user.is_authenticated:
        return redirect('login')

    today = date.today()
    soon = today + timedelta(days=EXPIRY_SOON_DAYS)

    context = {
        'dealer_count': Dealer.objects.count(),
        'medicine_count': Medicine.objects.count(),
        'customer_count': Customer.objects.count(),
        'purchase_count': Purchase.objects.count(),
        'low_stock_count': Medicine.objects.filter(stock__lt=LOW_STOCK_THRESHOLD).count(),
        'low_stock_medicines': Medicine.objects.filter(stock__lt=LOW_STOCK_THRESHOLD).order_by('stock')[:5],
        'recent_purchases': Purchase.objects.order_by('-id')[:5],
        'expired_count': Medicine.objects.filter(expiry_date__lt=today).count(),
        'expiring_soon_count': Medicine.objects.filter(expiry_date__gte=today, expiry_date__lte=soon).count(),
        'expiry_medicines': Medicine.objects.filter(expiry_date__lte=soon).order_by('expiry_date')[:5],
        'today': today,
    }
    return render(request, 'pharma/index.html', context)


# ---------------- Dealer ----------------
@staff_or_admin_required
def dealerform(request):
    return render(request, 'pharma/dealer.html', {'add': True})


@staff_or_admin_required
def dealerforminsert(request):
    try:
        dealer = Dealer(
            dname=request.POST['dname'],
            address=request.POST['address'],
            phn_no=request.POST['pno'],
            email=request.POST['email']
        )
        dealer.save()
        AuditLog.log(request.user, 'create', 'Dealer', dealer.id, f"Added dealer '{dealer.dname}'")
        messages.success(request, "✅ New dealer added successfully.")
    except IntegrityError:
        return render(request, "pharma/new.html")
    return redirect('dealertable')


@staff_or_admin_required
def dealerformupdate(request, foo):
    try:
        dealer = Dealer.objects.get(pk=foo)
        dealer.dname = request.POST['dname']
        dealer.address = request.POST['address']
        dealer.phn_no = request.POST['pno']
        dealer.email = request.POST['email']
        dealer.save()
        AuditLog.log(request.user, 'update', 'Dealer', dealer.id, f"Updated dealer '{dealer.dname}'")
        messages.success(request, "✅ Dealer details updated.")
    except IntegrityError:
        return render(request, "pharma/new.html")
    return redirect('dealertable')


@staff_or_admin_required
def dealerformview(request, foo):
    return render(request, 'pharma/dealer.html', {'dealer': Dealer.objects.get(pk=foo)})


@admin_required
def dealerformdelete(request, foo):
    dealer = Dealer.objects.get(pk=foo)
    dname = dealer.dname
    dealer.delete()
    AuditLog.log(request.user, 'delete', 'Dealer', foo, f"Deleted dealer '{dname}'")
    messages.success(request, "✅ Dealer deleted.")
    return redirect('dealertable')


@staff_or_admin_required
def dealertable(request):
    q = request.GET.get('q', '').strip()
    dealers = Dealer.objects.all().order_by('-id')
    if q:
        dealers = dealers.filter(
            Q(dname__icontains=q) | Q(address__icontains=q) | Q(phn_no__icontains=q) | Q(email__icontains=q)
        )
    return render(request, 'pharma/dealertable.html', {"dealer": _paginate(request, dealers), "q": q})


@staff_or_admin_required
def dealertable_export(request):
    q = request.GET.get('q', '').strip()
    dealers = Dealer.objects.all().order_by('-id')
    if q:
        dealers = dealers.filter(
            Q(dname__icontains=q) | Q(address__icontains=q) | Q(phn_no__icontains=q) | Q(email__icontains=q)
        )
    rows = [(d.id, d.dname, d.address, d.phn_no, d.email) for d in dealers]
    return _csv_response('dealers.csv', ['ID', 'Dealer Name', 'Address', 'Phone Number', 'Email'], rows)


# ---------------- Staff (Employee) ----------------
@admin_required
def empform(request):
    return render(request, 'pharma/emp.html', {'add': True})


@admin_required
def empforminsert(request):
    if request.method == "POST":
        try:
            with transaction.atomic():
                user = User(
                    username=request.POST.get('username'),
                    email=request.POST.get('email'),
                    role='staff',
                    is_active=True,
                )
                user.set_password(request.POST.get('password'))
                user.save()

                emp = Employee(
                    user=user,
                    e_id=request.POST.get('eid'),
                    fname=request.POST.get('fname'),
                    lname=request.POST.get('lname'),
                    address=request.POST.get('address'),
                    email=request.POST.get('email'),
                    sal=request.POST.get('sal'),
                    phn_no=request.POST.get('pno')
                )
                emp.save()
            AuditLog.log(request.user, 'create', 'Employee', emp.id, f"Added staff '{user.username}'")
            messages.success(request, "✅ New staff account created successfully.")
        except IntegrityError:
            messages.error(request, "❌ Staff with this ID/Email/Phone/Username already exists.")
            return render(request, "pharma/emp.html", {"add": True})
        except (ValueError, TypeError):
            messages.error(request, "❌ Employee ID must be a whole number.")
            return render(request, "pharma/emp.html", {"add": True})
        return redirect('emptable')

    return render(request, "pharma/emp.html", {"add": True})


@admin_required
def empformupdate(request, foo):
    try:
        emp = Employee.objects.select_related('user').get(pk=foo)
        emp.e_id = request.POST['eid']
        emp.fname = request.POST['fname']
        emp.lname = request.POST['lname']
        emp.address = request.POST['address']
        emp.phn_no = request.POST['pno']
        emp.email = request.POST['email']
        emp.sal = request.POST['sal']
        emp.save()

        emp.user.username = request.POST.get('username', emp.user.username)
        emp.user.email = emp.email
        new_password = request.POST.get('password')
        if new_password:
            emp.user.set_password(new_password)
        emp.user.save()

        AuditLog.log(request.user, 'update', 'Employee', emp.id, f"Updated staff '{emp.user.username}'")
        messages.success(request, "✅ Staff details updated.")
    except IntegrityError:
        return render(request, "pharma/new.html")
    except (ValueError, TypeError):
        messages.error(request, "❌ Employee ID must be a whole number.")
        return redirect('empformview', foo=foo)
    return redirect('emptable')


@admin_required
def empformview(request, foo):
    return render(request, 'pharma/emp.html', {'emp': Employee.objects.select_related('user').get(pk=foo)})


@admin_required
def empformtoggle(request, foo):
    emp = Employee.objects.select_related('user').get(pk=foo)
    emp.user.is_active = not emp.user.is_active
    emp.user.save()
    AuditLog.log(
        request.user,
        'reactivate' if emp.user.is_active else 'deactivate',
        'Employee', emp.id,
        f"{'Reactivated' if emp.user.is_active else 'Deactivated'} staff '{emp.user.username}'"
    )
    messages.success(request, f"✅ Staff account {'reactivated' if emp.user.is_active else 'deactivated'}.")
    return redirect('emptable')


@admin_required
def emptable(request):
    q = request.GET.get('q', '').strip()
    emps = Employee.objects.select_related('user').all().order_by('-id')
    if q:
        emps = emps.filter(
            Q(fname__icontains=q) | Q(lname__icontains=q) | Q(email__icontains=q) |
            Q(phn_no__icontains=q) | Q(user__username__icontains=q)
        )
    return render(request, 'pharma/emptable.html', {"emp": _paginate(request, emps), "q": q})


# ---------------- Customer ----------------
@staff_or_admin_required
def custform(request):
    return render(request, 'pharma/cust.html', {'add': True})


@staff_or_admin_required
def custforminsert(request):
    try:
        cust = Customer(
            fname=request.POST['fname'],
            lname=request.POST['lname'],
            address=request.POST['address'],
            phn_no=request.POST['pno'],
            email=request.POST.get('email', '').strip() or None
        )
        cust.save()
        AuditLog.log(request.user, 'create', 'Customer', cust.id, f"Added customer '{cust.fname} {cust.lname}'")
        messages.success(request, "✅ New customer added successfully.")
    except IntegrityError:
        return render(request, "pharma/new.html")
    return redirect('custtable')


@staff_or_admin_required
def custformupdate(request, foo):
    try:
        cust = Customer.objects.get(pk=foo)
        cust.fname = request.POST['fname']
        cust.lname = request.POST['lname']
        cust.address = request.POST['address']
        cust.phn_no = request.POST['pno']
        cust.email = request.POST.get('email', '').strip() or None
        cust.save()
        AuditLog.log(request.user, 'update', 'Customer', cust.id, f"Updated customer '{cust.fname} {cust.lname}'")
        messages.success(request, "✅ Customer details updated.")
    except IntegrityError:
        return render(request, "pharma/new.html")
    return redirect('custtable')


@staff_or_admin_required
def custformview(request, foo):
    return render(request, 'pharma/cust.html', {'cust': Customer.objects.get(pk=foo)})


@admin_required
def custformdelete(request, foo):
    cust = Customer.objects.get(pk=foo)
    name = f"{cust.fname} {cust.lname}"
    cust.delete()
    AuditLog.log(request.user, 'delete', 'Customer', foo, f"Deleted customer '{name}'")
    messages.success(request, "✅ Customer deleted.")
    return redirect('custtable')


@staff_or_admin_required
def custtable(request):
    q = request.GET.get('q', '').strip()
    custs = Customer.objects.all().order_by('-id')
    if q:
        custs = custs.filter(
            Q(fname__icontains=q) | Q(lname__icontains=q) | Q(phn_no__icontains=q) | Q(email__icontains=q)
        )
    return render(request, 'pharma/custtable.html', {"cust": _paginate(request, custs), "q": q})


@staff_or_admin_required
def custtable_export(request):
    q = request.GET.get('q', '').strip()
    custs = Customer.objects.all().order_by('-id')
    if q:
        custs = custs.filter(
            Q(fname__icontains=q) | Q(lname__icontains=q) | Q(phn_no__icontains=q) | Q(email__icontains=q)
        )
    rows = [(c.id, c.fname, c.lname, c.address, c.phn_no, c.email or '') for c in custs]
    return _csv_response('customers.csv', ['ID', 'First Name', 'Last Name', 'Address', 'Phone Number', 'Email'], rows)


# ---------------- Medicine ----------------
@staff_or_admin_required
def medform(request):
    dealers = Dealer.objects.all()
    return render(request, 'pharma/med.html', {'add': True, 'dealers': dealers, 'unit_choices': Medicine.UNIT_CHOICES})


@staff_or_admin_required
def medforminsert(request):
    try:
        dealer_name = request.POST['dname']

        if not Dealer.objects.filter(dname=dealer_name).exists():
            messages.error(request, "🚫 Dealer not found. Please add dealer first.")
            return redirect('medtable')

        med = Medicine(
            m_id=request.POST['mid'],
            mname=request.POST['mname'],
            dname=dealer_name,
            desc=request.POST['desc'],
            price=request.POST['price'],
            stock=request.POST['stock'],
            unit=request.POST.get('unit', 'tablet'),
            batch_no=request.POST.get('batch_no', ''),
            expiry_date=request.POST.get('expiry_date') or None,
            prescription_required=request.POST.get('prescription_required') == 'on',
        )
        med.save()
        AuditLog.log(request.user, 'create', 'Medicine', med.id, f"Added medicine '{med.mname}'")
        messages.success(request, "✅ New medicine added successfully.")

    except IntegrityError:
        return render(request, "pharma/new.html")
    except (ValueError, TypeError):
        messages.error(request, "❌ Stock must be a whole number and expiry date must be valid.")
        return redirect('medform')

    return redirect('medtable')


@staff_or_admin_required
def medformupdate(request, foo):
    try:
        med = Medicine.objects.get(pk=foo)
        med.m_id = request.POST['mid']
        med.mname = request.POST['mname']
        med.dname = request.POST['dname']
        med.desc = request.POST['desc']
        med.price = request.POST['price']
        med.stock = request.POST['stock']
        med.unit = request.POST.get('unit', 'tablet')
        med.batch_no = request.POST.get('batch_no', '')
        med.expiry_date = request.POST.get('expiry_date') or None
        med.prescription_required = request.POST.get('prescription_required') == 'on'
        med.save()
        AuditLog.log(request.user, 'update', 'Medicine', med.id, f"Updated medicine '{med.mname}'")
        messages.success(request, "✅ Medicine details updated.")
    except IntegrityError:
        return render(request, "pharma/new.html")
    except (ValueError, TypeError):
        messages.error(request, "❌ Stock must be a whole number and expiry date must be valid.")
        return redirect('medformview', foo=foo)
    return redirect('medtable')


@staff_or_admin_required
def medformview(request, foo):
    med = Medicine.objects.get(pk=foo)
    dealers = Dealer.objects.all()
    return render(request, 'pharma/med.html', {'med': med, 'dealers': dealers, 'unit_choices': Medicine.UNIT_CHOICES})


@admin_required
def medformdelete(request, foo):
    med = Medicine.objects.get(pk=foo)
    mname = med.mname
    med.delete()
    AuditLog.log(request.user, 'delete', 'Medicine', foo, f"Deleted medicine '{mname}'")
    messages.success(request, "✅ Medicine deleted.")
    return redirect('medtable')


@staff_or_admin_required
def medtable(request):
    q = request.GET.get('q', '').strip()
    meds = Medicine.objects.all().order_by('-id')
    if q:
        meds = meds.filter(Q(mname__icontains=q) | Q(m_id__icontains=q) | Q(dname__icontains=q))
    today = date.today()
    soon = today + timedelta(days=EXPIRY_SOON_DAYS)
    return render(request, 'pharma/medtable.html', {
        "med": _paginate(request, meds), "q": q, "today": today, "soon": soon,
    })


@staff_or_admin_required
def medtable_export(request):
    q = request.GET.get('q', '').strip()
    meds = Medicine.objects.all().order_by('-id')
    if q:
        meds = meds.filter(Q(mname__icontains=q) | Q(m_id__icontains=q) | Q(dname__icontains=q))
    rows = [
        (m.id, m.m_id, m.mname, m.dname, m.price, m.stock, m.unit, m.batch_no, m.expiry_date or '', m.prescription_required)
        for m in meds
    ]
    return _csv_response(
        'medicines.csv',
        ['ID', 'Code', 'Name', 'Dealer', 'Price', 'Stock', 'Unit', 'Batch No', 'Expiry Date', 'Prescription Required'],
        rows
    )


MEDICINE_IMPORT_HEADER = [
    'm_id', 'mname', 'dname', 'desc', 'price', 'stock', 'unit', 'batch_no', 'expiry_date', 'prescription_required'
]
MEDICINE_IMPORT_UNITS = {choice[0] for choice in Medicine.UNIT_CHOICES}


@staff_or_admin_required
def medimport_template(request):
    sample_rows = [
        ['MED001', 'Napa 500mg', 'HealthPlus Distributors', 'Paracetamol tablet', '5', '100', 'tablet', 'B-2026-01', '2027-01-01', 'FALSE'],
    ]
    return _csv_response('medicine_import_template.csv', MEDICINE_IMPORT_HEADER, sample_rows)


@staff_or_admin_required
def medimportform(request):
    if request.method == "POST":
        upload = request.FILES.get('file')
        if not upload:
            messages.error(request, "❌ Please choose a CSV file to upload.")
            return redirect('medimportform')

        try:
            decoded = upload.read().decode('utf-8-sig').splitlines()
        except UnicodeDecodeError:
            messages.error(request, "❌ Could not read that file — please upload a CSV file.")
            return redirect('medimportform')

        reader = csv.DictReader(decoded)
        created, updated, errors = 0, 0, []

        for i, row in enumerate(reader, start=2):  # row 1 is the header
            m_id = (row.get('m_id') or '').strip()
            mname = (row.get('mname') or '').strip()
            dname = (row.get('dname') or '').strip()

            if not m_id or not mname:
                errors.append(f"Row {i}: m_id and mname are required.")
                continue

            if not Dealer.objects.filter(dname=dname).exists():
                errors.append(f"Row {i}: dealer '{dname}' not found.")
                continue

            unit = (row.get('unit') or 'tablet').strip().lower() or 'tablet'
            if unit not in MEDICINE_IMPORT_UNITS:
                errors.append(f"Row {i}: unit '{unit}' is not valid.")
                continue

            try:
                stock = int(row.get('stock') or 0)
            except (ValueError, TypeError):
                errors.append(f"Row {i}: stock must be a whole number.")
                continue

            expiry_date = (row.get('expiry_date') or '').strip() or None
            prescription_required = (row.get('prescription_required') or '').strip().lower() in ('true', 'yes', '1')

            try:
                med, was_created = Medicine.objects.update_or_create(
                    m_id=m_id,
                    defaults={
                        'mname': mname,
                        'dname': dname,
                        'desc': (row.get('desc') or '').strip(),
                        'price': (row.get('price') or '').strip(),
                        'stock': stock,
                        'unit': unit,
                        'batch_no': (row.get('batch_no') or '').strip(),
                        'expiry_date': expiry_date,
                        'prescription_required': prescription_required,
                    }
                )
            except (IntegrityError, ValueError):
                errors.append(f"Row {i}: could not save '{mname}' (duplicate or invalid data).")
                continue

            if was_created:
                created += 1
            else:
                updated += 1

        if created or updated:
            AuditLog.log(
                request.user, 'create', 'Medicine', '-',
                f"Bulk imported medicines: {created} created, {updated} updated, {len(errors)} errors"
            )
            messages.success(request, f"✅ Import finished: {created} created, {updated} updated.")
        if errors:
            messages.warning(request, f"⚠️ {len(errors)} row(s) skipped — see details below.")

        return render(request, 'pharma/medimport.html', {'errors': errors, 'created': created, 'updated': updated, 'ran': True})

    return render(request, 'pharma/medimport.html')


# ---------------- Stock In (restock from dealer) ----------------
@staff_or_admin_required
def stockinform(request):
    medicines = Medicine.objects.all().order_by('mname')
    return render(request, 'pharma/stockin.html', {'medicines': medicines})


@staff_or_admin_required
def stockininsert(request):
    if request.method == "POST":
        mname = request.POST.get('mname')
        try:
            medicine = Medicine.objects.get(mname=mname)
        except Medicine.DoesNotExist:
            messages.error(request, f"❌ '{mname}' is not a known medicine.")
            return redirect('stockinform')

        try:
            qty = _to_int(request.POST.get('qty'))
            unit_cost = _to_int(request.POST.get('unit_cost') or 0)
        except (ValueError, TypeError):
            messages.error(request, "❌ Quantity and unit cost must be whole numbers.")
            return redirect('stockinform')

        batch_no = request.POST.get('batch_no', '')
        expiry_date = request.POST.get('expiry_date') or None

        stock_in = StockIn(
            dname=medicine.dname,
            mname=medicine.mname,
            qty=qty,
            unit_cost=unit_cost,
            batch_no=batch_no,
            expiry_date=expiry_date,
            received_by=request.user,
        )
        stock_in.save()

        medicine.stock += qty
        if batch_no:
            medicine.batch_no = batch_no
        if expiry_date:
            medicine.expiry_date = expiry_date
        medicine.save()

        AuditLog.log(
            request.user, 'create', 'StockIn', stock_in.id,
            f"Restocked {qty} x '{medicine.mname}' from {medicine.dname}"
        )
        messages.success(request, f"✅ Restocked {qty} units of '{medicine.mname}'.")
        return redirect('stockintable')

    return redirect('stockinform')


@staff_or_admin_required
def stockintable(request):
    q = request.GET.get('q', '').strip()
    entries = StockIn.objects.select_related('received_by').all()
    if q:
        entries = entries.filter(Q(mname__icontains=q) | Q(dname__icontains=q))
    return render(request, 'pharma/stockintable.html', {"entries": _paginate(request, entries), "q": q})


# ---------------- Purchase ----------------
@staff_or_admin_required
def purchaseform(request):
    medicines = Medicine.objects.all()
    medicines_data = [{'name': m.mname, 'price': m.price, 'rx': m.prescription_required, 'stock': m.stock} for m in medicines]
    return render(request, 'pharma/purchase.html', {'add': True, 'medicines': medicines, 'medicines_data': medicines_data})


@staff_or_admin_required
def customer_lookup(request):
    phn_no = request.GET.get('phn', '').strip()
    cust = Customer.objects.filter(phn_no=phn_no).first() if phn_no else None
    if cust:
        return JsonResponse({'found': True, 'fname': cust.fname, 'lname': cust.lname})
    return JsonResponse({'found': False})


@staff_or_admin_required
def purchaseforminsert(request):
    if request.method == "POST":
        pname = request.POST['pname']
        fname = request.POST.get('fname', '').strip()
        lname = request.POST.get('lname', '').strip()
        pno = request.POST['pno']
        prescription_ref = request.POST.get('prescription_ref', '')

        if not pno.strip():
            messages.error(request, "❌ Phone number is required.")
            return redirect('purchaseform')

        try:
            qty = _to_int(request.POST['qty'])
            price = _to_int(request.POST['price'])
            discount = _to_int(request.POST.get('discount') or 0)
            tax = _to_int(request.POST.get('tax') or 0)
        except (ValueError, TypeError):
            messages.error(request, "❌ Quantity, price, discount and tax must be whole numbers.")
            return redirect('purchaseform')

        try:
            medicine = Medicine.objects.get(mname=pname)
        except Medicine.DoesNotExist:
            messages.error(request, f"❌ '{pname}' is not available right now.")
            return redirect('purchaseform')

        if medicine.prescription_required and not prescription_ref.strip():
            messages.error(request, f"❌ '{pname}' requires a prescription reference.")
            return redirect('purchaseform')

        if medicine.stock < qty:
            messages.error(request, f"❌ Only {medicine.stock} units of '{pname}' are available.")
            return redirect('purchaseform')

        try:
            purchase = Purchase(
                pname=pname,
                fname=fname,
                lname=lname,
                qty=qty,
                phn_no=pno,
                price=price,
                discount=discount,
                tax=tax,
                total=max(0, price * qty - discount + tax),
                prescription_ref=prescription_ref,
            )
            purchase.save()

            medicine.stock -= qty
            medicine.save()

            _sync_customer(fname, lname, pno)
            customer_label = f"{fname} {lname}".strip() or pno

            AuditLog.log(
                request.user, 'create', 'Purchase', purchase.id,
                f"Sold {qty} x '{pname}' to {customer_label}"
            )
            messages.success(request, f"✅ Purchased {qty} units of '{pname}'.")

            if medicine.stock < LOW_STOCK_THRESHOLD:
                messages.warning(request, f"⚠️ Stock for '{pname}' is low: only {medicine.stock} units left.")

        except IntegrityError:
            return render(request, "pharma/new.html")

        return redirect('purchasetable')

    return redirect('purchaseform')


@staff_or_admin_required
def purchaseformupdate(request, foo):
    if request.method == "POST":
        try:
            purchase = Purchase.objects.get(pk=foo)
        except Purchase.DoesNotExist:
            messages.error(request, "❌ Purchase record not found.")
            return redirect('purchasetable')

        pname = request.POST['pname']
        fname = request.POST.get('fname', '').strip()
        lname = request.POST.get('lname', '').strip()
        pno = request.POST['pno']
        prescription_ref = request.POST.get('prescription_ref', '')

        if not pno.strip():
            messages.error(request, "❌ Phone number is required.")
            return redirect('purchaseformview', foo=foo)

        try:
            qty = _to_int(request.POST['qty'])
            price = _to_int(request.POST['price'])
            discount = _to_int(request.POST.get('discount') or 0)
            tax = _to_int(request.POST.get('tax') or 0)
        except (ValueError, TypeError):
            messages.error(request, "❌ Quantity, price, discount and tax must be whole numbers.")
            return redirect('purchaseformview', foo=foo)

        # Restore old stock first
        try:
            old_medicine = Medicine.objects.get(mname=purchase.pname)
            old_medicine.stock += purchase.qty
            old_medicine.save()
        except Medicine.DoesNotExist:
            pass

        try:
            medicine = Medicine.objects.get(mname=pname)
        except Medicine.DoesNotExist:
            messages.error(request, f"❌ '{pname}' is not available right now.")
            return redirect('purchaseform')

        if medicine.prescription_required and not prescription_ref.strip():
            messages.error(request, f"❌ '{pname}' requires a prescription reference.")
            return redirect('purchaseformview', foo=foo)

        if medicine.stock < qty:
            messages.error(request, f"❌ Only {medicine.stock} units of '{pname}' are available.")
            return redirect('purchaseform')

        try:
            purchase.pname = pname
            purchase.fname = fname
            purchase.lname = lname
            purchase.qty = qty
            purchase.phn_no = pno
            purchase.price = price
            purchase.discount = discount
            purchase.tax = tax
            purchase.total = max(0, price * qty - discount + tax)
            purchase.prescription_ref = prescription_ref
            purchase.save()

            medicine.stock -= qty
            medicine.save()

            _sync_customer(fname, lname, pno)
            customer_label = f"{fname} {lname}".strip() or pno

            AuditLog.log(
                request.user, 'update', 'Purchase', purchase.id,
                f"Updated purchase of '{pname}' for {customer_label}"
            )
            messages.success(request, f"✅ Purchase updated successfully.")

            if medicine.stock < LOW_STOCK_THRESHOLD:
                messages.warning(request, f"⚠️ Stock for '{pname}' is low: only {medicine.stock} units left.")

        except IntegrityError:
            return render(request, "pharma/new.html")

        return redirect('purchasetable')

    return redirect('purchaseform')


@staff_or_admin_required
def purchaseformview(request, foo):
    purchase = Purchase.objects.get(pk=foo)
    medicines = Medicine.objects.all()
    medicines_data = [{'name': m.mname, 'price': m.price, 'rx': m.prescription_required, 'stock': m.stock} for m in medicines]
    return render(request, 'pharma/purchase.html', {
        'purchase': purchase,
        'medicines': medicines,
        'medicines_data': medicines_data,
    })


@staff_or_admin_required
def purchaseformreturn(request, foo):
    if request.method == "POST":
        try:
            purchase = Purchase.objects.get(pk=foo)
        except Purchase.DoesNotExist:
            messages.error(request, "❌ Purchase record not found.")
            return redirect('purchasetable')

        if purchase.is_returned:
            messages.error(request, "❌ This purchase was already returned.")
            return redirect('purchasetable')

        reason = request.POST.get('reason', '').strip()
        purchase.is_returned = True
        purchase.return_reason = reason
        purchase.returned_at = timezone.now()
        purchase.save()

        try:
            medicine = Medicine.objects.get(mname=purchase.pname)
            medicine.stock += purchase.qty
            medicine.save()
        except Medicine.DoesNotExist:
            pass

        AuditLog.log(
            request.user, 'update', 'Purchase', purchase.id,
            f"Returned purchase of '{purchase.pname}' — {reason or 'no reason given'}"
        )
        messages.success(request, "✅ Purchase marked as returned, stock restored.")
    return redirect('purchasetable')


@admin_required
def purchaseformdelete(request, foo):
    try:
        purchase = Purchase.objects.get(pk=foo)
        if not purchase.is_returned:
            try:
                medicine = Medicine.objects.get(mname=purchase.pname)
                medicine.stock += purchase.qty
                medicine.save()
            except Medicine.DoesNotExist:
                pass

        pname = purchase.pname
        purchase.delete()
        AuditLog.log(request.user, 'delete', 'Purchase', foo, f"Deleted purchase of '{pname}'")
        messages.success(request, "✅ Purchase deleted and stock restored.")
    except Purchase.DoesNotExist:
        messages.error(request, "❌ Purchase record not found.")

    return redirect('purchasetable')


@staff_or_admin_required
def purchasetable(request):
    q = request.GET.get('q', '').strip()
    purchases = Purchase.objects.all().order_by('-id')
    if q:
        purchases = purchases.filter(
            Q(pname__icontains=q) | Q(fname__icontains=q) | Q(lname__icontains=q) | Q(phn_no__icontains=q)
        )
    return render(request, 'pharma/purchasetable.html', {"purchase": _paginate(request, purchases), "q": q})


@staff_or_admin_required
def purchasetable_export(request):
    q = request.GET.get('q', '').strip()
    purchases = Purchase.objects.all().order_by('-id')
    if q:
        purchases = purchases.filter(
            Q(pname__icontains=q) | Q(fname__icontains=q) | Q(lname__icontains=q) | Q(phn_no__icontains=q)
        )
    rows = [
        (p.id, p.pname, p.fname, p.lname, p.phn_no, p.price, p.qty, p.discount, p.tax, p.total,
         'Yes' if p.is_returned else 'No')
        for p in purchases
    ]
    return _csv_response(
        'sales.csv',
        ['ID', 'Medicine', 'First Name', 'Last Name', 'Phone Number', 'Price', 'Qty', 'Discount', 'Tax', 'Total', 'Returned'],
        rows
    )


@staff_or_admin_required
def purchaseinvoice(request, foo):
    purchase = Purchase.objects.get(pk=foo)
    return render(request, 'pharma/invoice.html', {'purchase': purchase})


# ---------------- Audit Log ----------------
@admin_required
def auditlogtable(request):
    q = request.GET.get('q', '').strip()
    logs = AuditLog.objects.select_related('user').all()
    if q:
        logs = logs.filter(
            Q(user__username__icontains=q) | Q(model_name__icontains=q) | Q(description__icontains=q)
        )
    return render(request, 'pharma/auditlogtable.html', {"logs": _paginate(request, logs, per_page=30), "q": q})
