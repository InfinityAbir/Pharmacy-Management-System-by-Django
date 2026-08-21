from django.contrib.auth import get_user_model
from .models import Dealer, Employee, Customer, Medicine, Purchase, AuditLog
from django.shortcuts import render, redirect
from django.db import IntegrityError, transaction
from django.contrib import messages

from accounts.decorators import admin_required, staff_or_admin_required

User = get_user_model()


def medformview2(request):
    return render(request, 'pharma/medformview2.html')


def home(request):
    if not request.user.is_authenticated:
        return redirect('login')

    LOW_STOCK_THRESHOLD = 10
    context = {
        'dealer_count': Dealer.objects.count(),
        'medicine_count': Medicine.objects.count(),
        'customer_count': Customer.objects.count(),
        'purchase_count': Purchase.objects.count(),
        'low_stock_count': Medicine.objects.filter(stock__lt=LOW_STOCK_THRESHOLD).count(),
        'low_stock_medicines': Medicine.objects.filter(stock__lt=LOW_STOCK_THRESHOLD).order_by('stock')[:5],
        'recent_purchases': Purchase.objects.order_by('-id')[:5],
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
    return render(request, 'pharma/dealertable.html', {"dealer": Dealer.objects.all()})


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
    return render(request, 'pharma/emptable.html', {"emp": Employee.objects.select_related('user').all()})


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
            email=request.POST['email']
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
        cust.email = request.POST['email']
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
    return render(request, 'pharma/custtable.html', {"cust": Customer.objects.all()})


# ---------------- Medicine ----------------
@staff_or_admin_required
def medform(request):
    # Get all dealers for dropdown
    dealers = Dealer.objects.all()
    return render(request, 'pharma/med.html', {'add': True, 'dealers': dealers})


@staff_or_admin_required
def medforminsert(request):
    try:
        dealer_name = request.POST['dname']

        # Check if dealer exists
        if not Dealer.objects.filter(dname=dealer_name).exists():
            messages.error(request, "🚫 Dealer not found. Please add dealer first.")
            return redirect('medtable')

        # Add medicine if dealer exists
        med = Medicine(
            m_id=request.POST['mid'],
            mname=request.POST['mname'],
            dname=dealer_name,
            desc=request.POST['desc'],
            price=request.POST['price'],
            stock=request.POST['stock']
        )
        med.save()
        AuditLog.log(request.user, 'create', 'Medicine', med.id, f"Added medicine '{med.mname}'")
        messages.success(request, "✅ New medicine added successfully.")

    except IntegrityError:
        return render(request, "pharma/new.html")
    except (ValueError, TypeError):
        messages.error(request, "❌ Stock must be a whole number.")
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
        med.save()
        AuditLog.log(request.user, 'update', 'Medicine', med.id, f"Updated medicine '{med.mname}'")
        messages.success(request, "✅ Medicine details updated.")
    except IntegrityError:
        return render(request, "pharma/new.html")
    except (ValueError, TypeError):
        messages.error(request, "❌ Stock must be a whole number.")
        return redirect('medformview', foo=foo)
    return redirect('medtable')


@staff_or_admin_required
def medformview(request, foo):
    med = Medicine.objects.get(pk=foo)
    dealers = Dealer.objects.all()  # Pass dealers for dropdown
    return render(request, 'pharma/med.html', {'med': med, 'dealers': dealers})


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
    return render(request, 'pharma/medtable.html', {"med": Medicine.objects.all()})


# ---------------- Purchase ----------------
@staff_or_admin_required
def purchaseform(request):
    medicines = Medicine.objects.all()
    return render(request, 'pharma/purchase.html', {'add': True, 'medicines': medicines})


@staff_or_admin_required
def purchaseforminsert(request):
    if request.method == "POST":
        pname = request.POST['pname']
        fname = request.POST['fname']
        lname = request.POST['lname']
        pno = request.POST['pno']

        try:
            qty = int(request.POST['qty'])
            price = int(request.POST['price'])
        except (ValueError, TypeError):
            messages.error(request, "❌ Quantity and price must be whole numbers.")
            return redirect('purchaseform')

        try:
            medicine = Medicine.objects.get(mname=pname)
        except Medicine.DoesNotExist:
            messages.error(request, f"❌ '{pname}' is not available right now.")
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
                total=price * qty
            )
            purchase.save()

            medicine.stock -= qty
            medicine.save()

            AuditLog.log(
                request.user, 'create', 'Purchase', purchase.id,
                f"Sold {qty} x '{pname}' to {fname} {lname}"
            )
            messages.success(request, f"✅ Purchased {qty} units of '{pname}'.")

            # Low stock alert threshold
            LOW_STOCK_THRESHOLD = 10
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
        fname = request.POST['fname']
        lname = request.POST['lname']
        pno = request.POST['pno']

        try:
            qty = int(request.POST['qty'])
            price = int(request.POST['price'])
        except (ValueError, TypeError):
            messages.error(request, "❌ Quantity and price must be whole numbers.")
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
            purchase.total = price * qty
            purchase.save()

            medicine.stock -= qty
            medicine.save()

            AuditLog.log(
                request.user, 'update', 'Purchase', purchase.id,
                f"Updated purchase of '{pname}' for {fname} {lname}"
            )
            messages.success(request, f"✅ Purchase updated successfully.")

            # Low stock alert threshold
            LOW_STOCK_THRESHOLD = 10
            if medicine.stock < LOW_STOCK_THRESHOLD:
                messages.warning(request, f"⚠️ Stock for '{pname}' is low: only {medicine.stock} units left.")

        except IntegrityError:
            return render(request, "pharma/new.html")

        return redirect('purchasetable')

    return redirect('purchaseform')


@staff_or_admin_required
def purchaseformview(request, foo):
    purchase = Purchase.objects.get(pk=foo)
    medicines = Medicine.objects.all()   # also send medicines for dropdown
    return render(request, 'pharma/purchase.html', {
        'purchase': purchase,
        'medicines': medicines
    })


@admin_required
def purchaseformdelete(request, foo):
    try:
        purchase = Purchase.objects.get(pk=foo)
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
    # Get all purchases ordered by ID descending (newest first)
    purchase = Purchase.objects.all().order_by('-id')
    return render(request, 'pharma/purchasetable.html', {"purchase": purchase})


# ---------------- Audit Log ----------------
@admin_required
def auditlogtable(request):
    logs = AuditLog.objects.select_related('user').all()[:500]
    return render(request, 'pharma/auditlogtable.html', {"logs": logs})
