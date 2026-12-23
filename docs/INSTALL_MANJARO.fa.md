# نصب xray-proxy روی مانجارو

`xray-proxy` یک کتابخانهٔ پایتون است، نه برنامهٔ VPN سراسری. این کتابخانه Xray-core را همراه خود نصب نمی‌کند؛ باید هر دو را جداگانه نصب کنید. فقط درخواست‌هایی که از نشست `requests` تنظیم‌شده می‌فرستید از پروکسی عبور می‌کنند.

## ۱. نصب ابزارهای پایتون

```bash
sudo pacman -S --needed git python python-pip
```

## ۲. دریافت و نصب کتابخانه

```bash
git clone https://github.com/herotux/xray-proxy.git
cd xray-proxy
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install '.[socks]'
```

هر بار که ترمینال تازه‌ای باز می‌کنید، برای استفاده از کتابخانه به پوشهٔ پروژه بروید و محیط مجازی را دوباره فعال کنید:

```bash
cd xray-proxy
source .venv/bin/activate
```

## ۳. نصب جداگانهٔ Xray-core

اگر AUR در Pamac فعال است، بستهٔ `xray-bin` را جست‌وجو و نصب کنید:

```bash
pamac search xray-bin
pamac build xray-bin
```

بسته‌های AUR توسط جامعه نگهداری می‌شوند و رسمیِ Manjaro یا Xray نیستند؛ پیش از نصب، جزئیات بسته را بررسی کنید. اگر از روش دیگری Xray-core را نصب کرده‌اید، مطمئن شوید فایل اجرایی آن در `PATH` است یا مسیر کاملش را هنگام ساختن `XrayProxy` با پارامتر `xray_path` بدهید.

برای بررسی نصب:

```bash
xray version
python -c "import xray_proxy; print('xray_proxy is ready')"
```

## استفاده

کتابخانه را در کد پایتون با `XrayProxy`، `SubscriptionProxy` یا `SubscriptionFailoverSession` به کار ببرید. برای نمونه‌های استفاده و جزئیات هر حالت، [راهنمای API](API_REFERENCE.md) را ببینید.

پیوندهای VLESS/VMess و آدرس اشتراک، اطلاعات دسترسی خصوصی‌اند؛ آن‌ها را در مخزن، گزارش‌ها یا پیام‌های عمومی قرار ندهید. شنوندهٔ SOCKS فقط روی loopback محلی اجرا می‌شود و این کتابخانه مسیر شبکهٔ کل سیستم را تغییر نمی‌دهد.
