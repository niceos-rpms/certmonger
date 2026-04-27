%bcond_with xmlrpc

Name:           certmonger
Version:        0.79.20
Release:        1%{?dist}
Summary:        Tool for automatic certificate enrollment and renewal
Summary(ru):    Утилита для автоматического получения и обновления сертификатов
License:        GPL-3.0-or-later
URL:            http://pagure.io/certmonger/
Source0:        https://pagure.io/certmonger/archive/%{version}/%{name}-%{version}.tar.gz

Source1:        ipvsadm.service
Source2:        ipvsadm-config
Patch0:         https://src.fedoraproject.org/rpms/certmonger/raw/rawhide/f/0003-ipvsadm-use-CFLAGS-and-LDFLAGS-environment-variables.patch

Packager:       NICE SOFT GROUP LLC (ООО "НАЙС СОФТ ГРУПП") 5024245440 <niceos@ncsgp.ru>
Vendor:         NiceSOFT
Distribution:   NiceOS.Core
BugURL:         https://bugs.niceos.ru/
VCS:            https://specs.niceos.ru/rmps/%{name}

BuildRequires:  autoconf
BuildRequires:  automake
BuildRequires:  dbus-devel
BuildRequires:  dbus-x11
BuildRequires:  diffutils
BuildRequires:  dos2unix
BuildRequires:  expect
BuildRequires:  gcc
BuildRequires:  gettext-devel
BuildRequires:  jansson-devel
BuildRequires:  krb5-devel
BuildRequires:  libcurl-devel
BuildRequires:  libidn2-devel
BuildRequires:  libtalloc-devel
BuildRequires:  libtevent-devel
BuildRequires:  libuuid-devel
BuildRequires:  libxml2-devel
BuildRequires:  make
BuildRequires:  nspr-devel
BuildRequires:  nss
BuildRequires:  nss-devel
BuildRequires:  nss-tools
BuildRequires:  openldap-devel
BuildRequires:  openssl
BuildRequires:  openssl-devel
BuildRequires:  popt-devel
BuildRequires:  python3-dbus
BuildRequires:  systemd-rpm-macros
BuildRequires:  which
%if %{with xmlrpc}
BuildRequires:  xmlrpc-c-devel
%endif

Requires:       dbus
Requires:       systemd
%{?systemd_requires}

Conflicts:      libtevent < 0.9.13

%description
Certmonger is a certificate management service that can automatically request,
track, and renew X.509 certificates. It supports multiple certificate
authorities and certificate types and is useful for keeping service
certificates up to date.

%description -l ru
Certmonger — это сервис управления сертификатами, который позволяет
автоматически запрашивать, отслеживать и обновлять сертификаты X.509.
Поддерживает несколько центров сертификации и различные типы сертификатов и
полезен для поддержания актуальности сертификатов сервисов.

%prep
%setup -q -n %{name}-%{version}

%build
autoreconf -fi
%configure \
    --enable-systemd \
    --enable-tmpfiles \
    --with-homedir=%{_rundir}/certmonger \
%if %{with xmlrpc}
    --with-xmlrpc \
%endif
    --disable-dsa \
    --with-tmpdir=%{_rundir}/certmonger \
    --enable-pie \
    --enable-now

%if %{with xmlrpc}
# RU: В некоторых версиях xmlrpc-c-config возвращаются неполные параметры линковки — задаём их явно.
# EN: Some xmlrpc-c-config versions return incomplete linker flags, so we set them explicitly.
%make_build XMLRPC_LIBS="-lxmlrpc_client -lxmlrpc_util -lxmlrpc"
%else
%make_build
%endif

%install
%make_install
install -d -m 0755 %{buildroot}%{_localstatedir}/lib/certmonger/{cas,requests}
%find_lang %{name}

%check
make check

%post
%systemd_post certmonger.service
%tmpfiles_create %{_tmpfilesdir}/certmonger.conf || :
install -d -m 0755 %{_rundir}/certmonger >/dev/null 2>&1 || :

if [ $1 -eq 1 ] ; then
%{_bindir}/dbus-send --system --type=method_call \
    --dest=org.freedesktop.DBus / org.freedesktop.DBus.ReloadConfig >/dev/null 2>&1 || :
fi

%if %{without xmlrpc}
# RU: При обновлении удаляем старую конфигурацию certmaster CA.
# EN: On upgrade, remove the legacy certmaster CA configuration.
if [ $1 -gt 1 ] ; then
%{_bindir}/getcert remove-ca -c certmaster >/dev/null 2>&1 || :
fi
%endif

%preun
%systemd_preun certmonger.service

%postun
%systemd_postun_with_restart certmonger.service

%triggerin -- certmonger < 0.58
if [ $1 -gt 1 ] ; then
# RU: Если демон запущен, удаляем сведения о renewer dogtag.
# EN: If the daemon is running, remove the dogtag renewer CA entry.
objpath="$(
dbus-send --system --reply-timeout=10000 --dest=org.fedorahosted.certmonger --print-reply=o \
/org/fedorahosted/certmonger org.fedorahosted.certmonger.find_ca_by_nickname \
string:dogtag-ipa-renew-agent 2>/dev/null | sed -r 's,^ +,,g' || :
)"
if [ -n "$objpath" ] ; then
dbus-send --system --dest=org.fedorahosted.certmonger --print-reply \
/org/fedorahosted/certmonger org.fedorahosted.certmonger.remove_known_ca \
objpath:"$objpath" >/dev/null 2>/dev/null || :
fi

# RU: Удаляем файл данных на случай, если демон не запущен.
# EN: Remove on-disk data in case the daemon is not running.
for cafile in %{_localstatedir}/lib/certmonger/cas/* ; do
    if [ -f "$cafile" ] && grep -q '^id=dogtag-ipa-renew-agent$' "$cafile" ; then
        rm -f "$cafile"
    fi
done
fi
exit 0

%files -f %{name}.lang
%license LICENSE
%doc README.md STATUS doc/*.txt
%config(noreplace) %{_sysconfdir}/dbus-1/system.d/*
%{_datadir}/dbus-1/services/*
%{_datadir}/dbus-1/system-services/*
%dir %{_sysconfdir}/certmonger
%config(noreplace) %{_sysconfdir}/certmonger/certmonger.conf
%{_bindir}/*
%{_sbindir}/certmonger
%{_mandir}/man*/*
%{_libexecdir}/%{name}
%dir %{_localstatedir}/lib/certmonger
%dir %{_localstatedir}/lib/certmonger/cas
%dir %{_localstatedir}/lib/certmonger/requests
%ghost %dir %attr(0755,root,root) %{_rundir}/certmonger
%attr(0644,root,root) %config(noreplace) %{_tmpfilesdir}/certmonger.conf
%{_unitdir}/*

%changelog
* Tue Jan 13 2026 NiceOS Team <niceos@ncsgp.ru> - 0.79.20-1
- Initial build for NiceOS (Первая сборка для НАЙС.ОС)
