'use client';
import React, { createContext, useContext, useState, useEffect } from 'react';

export type Lang = 'en' | 'uz';

export const dictionary = {
  en: {
    // Auth
    'auth.subtitle': 'Sign in to your account',
    'auth.error': 'Login failed. Please check your credentials.',
    'auth.username': 'Username',
    'auth.password': 'Password',
    'auth.loading': 'Signing in...',
    'auth.loginBtn': 'Sign In',
    'auth.remember': 'Keep me signed in on this device (1 year)',

    // Audit
    'audit.title': 'Manual Opening Audit',
    'audit.export': 'Export Excel',
    'audit.warn': 'These events indicate turnstile was opened without face verification. All events are logged with timestamp, snapshot, and duty admin.',
    'audit.time': 'Timestamp',
    'audit.admin': 'Admin on Duty',
    'audit.snap': 'Snapshot',
    'audit.reason': 'Reason / Note',
    'audit.noSnap': 'No snapshot',
    'audit.enterReason': 'Enter reason...',
    'audit.clickAdd': 'Click to add reason...',
    'audit.empty': 'No manual openings recorded',

    // Live
    'live.title': 'Live Reception Monitor',
    'live.connected': 'Connected',
    'live.reconnecting': 'Reconnecting...',
    'live.waiting': 'Waiting for access events...',
    'live.subtext': 'Events will appear here in real-time',

    // LiveCard
    'card.manual': '⚠️ MANUAL TURNSTILE TRIGGER',
    'card.granted': '✅ ACCESS GRANTED',
    'card.exit': '🚪 EXIT RECORDED',
    'card.denied': '🚫 ACCESS DENIED',
    'card.unknown': '❓ UNKNOWN EVENT',
    'card.expires': 'Expires:',
    'card.visitsLeft': 'Visits left:',
    'card.logged': 'Snapshot logged. Telegram alert sent.',
    'card.admin': 'Admin on duty:',

    // Nav
    'nav.dashboard': 'Dashboard',
    'nav.live': 'Live Monitor',
    'nav.members': 'Members',
    'nav.audit': 'Audit Log',
    'nav.history': 'History',
    'nav.tariffs': 'Tariffs',
    'nav.profit': 'Profit',
    'nav.logout': 'Sign Out',
    
    // Theme/Lang
    'theme.light': 'Switch to light mode',
    'theme.dark': 'Switch to dark mode',
    'lang.switch': "O'zbek tiliga o'tish",

    // General
    'general.total': 'total',
    'general.active': 'Active',
    'general.expired': 'Expired',
    'general.frozen': 'Frozen',
    'general.expiring': 'Expiring soon',
    'general.all': 'All',
    'general.inactive': 'Inactive',
    'general.cancel': 'Cancel',
    'general.saving': 'Saving...',
    'general.save': 'Save',
    'general.confirm': 'Are you sure?',
    'general.delete': 'Delete',
    'general.unknown': 'Unknown',
    'general.today': 'Today',
    'general.search': 'Search by name or phone...',
    'general.back': 'Back',
    'general.close': 'Close',
    'general.next': 'Next',
    'general.create': 'Create',
    'general.edit': 'Edit',

    // Dashboard
    'dash.title': 'Dashboard',
    'dash.refresh': 'Refresh',
    'dash.live': 'Live',
    'dash.offline': 'Offline',
    'dash.totalMem': 'Total Members',
    'dash.todayIn': "Today's Entries",
    'dash.manualOp': 'Manual Opens',
    'dash.chart1': 'Monthly Traffic — Last 12 Months',
    'dash.chart2': 'Daily Traffic — This Month',
    'dash.chart3': "Today's Traffic by Hour",
    'dash.newClients': 'New Clients',
    'dash.checkIns': 'Check-ins',
    'dash.memStatus': 'Member Status',
    'dash.other': 'Other',
    'dash.expiring': 'Expiring Soon',
    'dash.viewAll': 'View All',
    'dash.noExpiring': 'No expirations in 7 days.',
    'dash.daysLeft': 'days left',
    'dash.recent': 'Recent Events',
    'dash.noEvents': 'No events yet.',
    'dash.feed': 'Live Feed',
    'dash.waiting': 'Waiting for live events...',
    'dash.connecting': 'Connecting...',
    'dash.face': 'FACE',
    'dash.manual': 'MANUAL',
    'dash.denied': 'DENIED',

    // Tariffs
    'tariff.title': 'Tariffs',
    'tariff.new': 'New Tariff',
    'tariff.special': 'Special (Admin)',
    'tariff.create': 'Create Tariff',
    'tariff.edit': 'Edit Tariff',
    'tariff.update': 'Update Tariff',
    'tariff.name': 'Tariff Name',
    'tariff.type': 'Type',
    'tariff.timeBased': 'Time-based',
    'tariff.timeDesc': 'Unlimited visits within period',
    'tariff.visitBased': 'Visit-based',
    'tariff.visitDesc': 'Fixed number of visits',
    'tariff.duration': 'Duration (days)',
    'tariff.limit': 'Visit Limit',
    'tariff.price': 'Price (UZS)',
    'tariff.preview': 'Preview',
    'tariff.notFound': 'No tariffs found',
    'tariff.createFirst': 'Create first tariff',
    'tariff.days': 'Days',
    'tariff.visits': 'Visits',
    'tariff.perDay': 'Per day',
    'tariff.totalPrice': 'Total Price',
    'tariff.created': 'Created',
    'tariff.egName': 'e.g., Monthly VIP',
    'tariff.egLimit': 'e.g., 12',
    'tariff.egPrice': 'e.g., 250000',

    // Members
    'members.title': 'Members',
    'members.register': 'Register Member',
    'members.notFound': 'No members found',
    'members.tryAdjust': 'Try adjusting filters',
    'members.col.name': 'Member',
    'members.col.phone': 'Phone',
    'members.col.device': 'Device ID',
    'members.col.subscription': 'Subscription',
    'members.col.status': 'Status',
    'members.col.joined': 'Joined',
    'members.noSubscription': 'No subscription',
    'members.expiringBanner': 'subscriptions expire within 7 days',
    'members.view': 'View',
    'members.expiresToday': 'Expires today',
    'members.daysLeft': 'days left',
    'members.visitsLeft': 'visits left',
    'members.expiresOn': 'Expires',

    // Member Details
    'member.back': 'Back to Members',
    'member.editInfo': 'Edit Member Info',
    'member.joined': 'Joined',
    'member.sub': 'Subscription',
    'member.freeze': 'Freeze',
    'member.addVisits': 'Add Visits',
    'member.addSub': 'Add Subscription',
    'member.noActiveSub': 'No active subscription',
    'member.freezeHistory': 'Freeze History',
    'member.unfreeze': 'Unfreeze',
    'member.accessHistory': 'Access History',
    'member.noAccessLogs': 'No access logs',
    'member.start': 'Start',
    'member.end': 'End',
    'member.visitsLeft': 'Visits Left',
    'member.freezes': 'Freezes',

    // Member Form
    'reg.header': 'Add new member',
    'reg.registerBtn': 'Register Member',
    'reg.daysShort': 'days',
    'reg.visitsShort': 'visits',
    'reg.unlimitedVisits': 'Unlimited visits',
    'reg.paymentType': 'Payment method',
    'reg.step1': 'Basic Info',
    'reg.step2': 'Photo',
    'reg.step3': 'Subscription',
    'reg.step4': 'Done',
    'reg.fullName': 'Full Name',
    'reg.phone': 'Phone Number',
    'reg.devId': 'Device User ID',
    'reg.devIdAuto': '(auto-assigned if blank)',
    'reg.faceInfo': 'After registration, the member face photo is automatically synced to the turnstile device via ISAPI.',
    'reg.uploadTitle': 'Upload or capture the member face photo.',
    'reg.uploadBtn': 'Upload File',
    'reg.webcamBtn': 'Use Webcam',
    'reg.changePhoto': 'Change photo',
    'reg.clickUpload': 'Click to upload',
    'reg.photoOpt': 'Photo is optional — add it later from the member profile.',
    'reg.choosePlan': 'Choose a subscription plan and apply a discount if needed.',
    'reg.selectTariff': 'Select Tariff',
    'reg.noSub': 'No subscription',
    'reg.assignLater': 'Assign later from profile',
    'reg.startDate': 'Start Date',
    'reg.discount': 'Discount',
    'reg.none': 'None',
    'reg.tPrice': 'Tariff price',
    'reg.toPay': 'To pay',
    'reg.ends': 'Ends:',
    'reg.success': 'Registered!',
    'reg.successMsg': 'added successfully.',
    'reg.subAssigned': 'Subscription assigned',
    'reg.faceSynced': 'Face photo synced to turnstile',
    'reg.photoSaved': 'Photo attached',
    'reg.viewProfile': 'View Profile',
    'reg.registering': 'Registering...'
  },
  uz: {
    // Auth
    'auth.subtitle': 'Tizimga kiring',
    'auth.error': 'Tizimga kirishda xatolik. Ma\'lumotlarni tekshiring.',
    'auth.username': 'Foydalanuvchi nomi',
    'auth.password': 'Parol',
    'auth.loading': 'Kirilmoqda...',
    'auth.loginBtn': 'Kirish',
    'auth.remember': 'Bu qurilmada eslab qol (1 yil)',

    // Audit
    'audit.title': "Qo'lda ochishlar tarixi",
    'audit.export': 'Excel yuklab olish',
    'audit.warn': "Ushbu hodisalar turniket yuzni aniqlamasdan ochilganligini bildiradi. Barcha hodisalar vaqt, rasm va navbatchi admin bilan saqlanadi.",
    'audit.time': 'Vaqti',
    'audit.admin': 'Navbatchi admin',
    'audit.snap': 'Rasm',
    'audit.reason': 'Sabab / Izoh',
    'audit.noSnap': "Rasm yo'q",
    'audit.enterReason': 'Sababni kiriting...',
    'audit.clickAdd': 'Izoh qoldirish uchun bosing...',
    'audit.empty': "Qo'lda ochishlar tarixi bo'sh",

    // Live
    'live.title': 'Jonli qabulxona kuzatuvi',
    'live.connected': 'Ulangan',
    'live.reconnecting': 'Qayta ulanmoqda...',
    'live.waiting': 'Kirish hodisalari kutilmoqda...',
    'live.subtext': 'Hodisalar bu yerda jonli tarzda paydo bo\'ladi',

    // LiveCard
    'card.manual': "⚠️ QO'LDA OCHILDI",
    'card.granted': "✅ KIRISHGA RUXSAT",
    'card.exit': "🚪 CHIQISH QAYD ETILDI",
    'card.denied': "🚫 KIRISH RAD ETILDI",
    'card.unknown': "❓ NOMA'LUM HODISA",
    'card.expires': "Tugash sanasi:",
    'card.visitsLeft': "Qolgan tashrif:",
    'card.logged': "Rasm saqlandi. Telegram xabar yuborildi.",
    'card.admin': "Navbatchi admin:",

    // Nav
    'nav.dashboard': 'Bosh sahifa',
    'nav.live': 'Jonli kuzatuv',
    'nav.members': 'Mijozlar',
    'nav.audit': 'Kirish tarixi',
    'nav.history': 'Tarix',
    'nav.tariffs': 'Ta\'riflar',
    'nav.profit': 'Moliyaviy',
    'nav.logout': 'Chiqish',

    // Theme/Lang
    'theme.light': 'Kunduzgi rejim',
    'theme.dark': 'Tungi rejim',
    'lang.switch': 'Switch to English',

    // General
    'general.total': 'ta jami',
    'general.active': 'Faol',
    'general.expired': 'Tugagan',
    'general.frozen': 'Muzlatilgan',
    'general.expiring': 'Tugayotgan',
    'general.all': 'Barchasi',
    'general.inactive': 'Faol emas',
    'general.cancel': 'Bekor qilish',
    'general.saving': 'Saqlanmoqda...',
    'general.save': 'Saqlash',
    'general.confirm': 'Haqiqatan ham ishonchingiz komilmi?',
    'general.delete': 'O\'chirish',
    'general.unknown': "Noma'lum",
    'general.today': 'Bugun',
    'general.search': 'Ism yoki telefon orqali qidiruv...',
    'general.back': 'Orqaga',
    'general.close': 'Yopish',
    'general.next': 'Keyingi',
    'general.create': 'Yaratish',
    'general.edit': 'Tahrirlash',

    // Dashboard
    'dash.title': 'Bosh sahifa',
    'dash.refresh': 'Yangilash',
    'dash.live': 'Jonli',
    'dash.offline': 'Oflayn',
    'dash.totalMem': 'Jami mijozlar',
    'dash.todayIn': 'Bugungi tashriflar',
    'dash.manualOp': "Qo'lda ochishlar",
    'dash.chart1': "Oylik tashriflar — So'nggi 12 oy",
    'dash.chart2': 'Kunlik tashriflar — Shu oy',
    'dash.chart3': 'Bugungi soatbay tashriflar',
    'dash.newClients': 'Yangi mijozlar',
    'dash.checkIns': 'Tashriflar',
    'dash.memStatus': 'Mijozlar holati',
    'dash.other': 'Boshqa',
    'dash.expiring': 'Tez orada muddati tugaydiganlar',
    'dash.viewAll': 'Barchasi',
    'dash.noExpiring': 'Kelgusi 7 kunda tugaydiganlar yo\'q.',
    'dash.daysLeft': 'kun qoldi',
    'dash.recent': "So'nggi hodisalar",
    'dash.noEvents': "Hozircha hodisalar yo'q.",
    'dash.feed': 'Jonli efir',
    'dash.waiting': 'Jonli hodisalar kutilmoqda...',
    'dash.connecting': 'Ulanmoqda...',
    'dash.face': 'YUZ',
    'dash.manual': 'QO\'LDA',
    'dash.denied': 'RAD ETILDI',

    // Tariffs
    'tariff.title': 'Ta\'riflar',
    'tariff.new': 'Yangi ta\'rif',
    'tariff.special': 'Maxsus (Admin)',
    'tariff.create': 'Ta\'rif yaratish',
    'tariff.edit': 'Ta\'rifni tahrirlash',
    'tariff.update': 'Saqlash',
    'tariff.name': 'Ta\'rif nomi',
    'tariff.type': 'Turi',
    'tariff.timeBased': 'Vaqtga asoslangan',
    'tariff.timeDesc': 'Cheksiz tashrif',
    'tariff.visitBased': 'Tashrifga asoslangan',
    'tariff.visitDesc': 'Belgilangan marta',
    'tariff.duration': 'Amal qilish muddati (kun)',
    'tariff.limit': 'Tashriflar soni',
    'tariff.price': 'Narxi (UZS)',
    'tariff.preview': 'Ko\'rinishi',
    'tariff.notFound': 'Ta\'riflar topilmadi',
    'tariff.createFirst': 'Birinchi ta\'rifni yaratish',
    'tariff.days': 'Muddat (kun)',
    'tariff.visits': 'Tashrif',
    'tariff.perDay': 'Kuniga',
    'tariff.totalPrice': 'Jami narx',
    'tariff.created': 'Yaratildi',
    'tariff.egName': 'masalan, Oylik VIP',
    'tariff.egLimit': 'masalan, 12',
    'tariff.egPrice': 'masalan, 250000',

    // Members
    'members.title': 'Mijozlar',
    'members.register': 'Mijoz qo\'shish',
    'members.notFound': 'Mijozlar topilmadi',
    'members.tryAdjust': 'Filtrlarni o\'zgartirib ko\'ring',
    'members.col.name': 'Ism-sharif',
    'members.col.phone': 'Telefon',
    'members.col.device': 'Qurilma ID',
    'members.col.subscription': 'Obuna',
    'members.col.status': 'Holati',
    'members.col.joined': 'Qo\'shilgan',
    'members.noSubscription': 'Obuna yo\'q',
    'members.expiringBanner': 'ta obuna 7 kun ichida tugaydi',
    'members.view': 'Ko\'rish',
    'members.expiresToday': 'Bugun tugaydi',
    'members.daysLeft': 'kun qoldi',
    'members.visitsLeft': 'tashrif qoldi',
    'members.expiresOn': 'Tugaydi',

    // Member Details
    'member.back': 'Mijozlarga qaytish',
    'member.editInfo': 'Mijoz ma\'lumotini tahrirlash',
    'member.joined': 'Qo\'shilgan',
    'member.sub': 'Obuna',
    'member.freeze': 'Muzlatish',
    'member.addVisits': 'Tashrif qo\'shish',
    'member.addSub': 'Obuna qo\'shish',
    'member.noActiveSub': 'Faol obuna yo\'q',
    'member.freezeHistory': 'Muzlatishlar tarixi',
    'member.unfreeze': 'Muzlatishni bekor qilish',
    'member.accessHistory': 'Kirishlar tarixi',
    'member.noAccessLogs': 'Kirishlar yo\'q',
    'member.start': 'Boshlanish',
    'member.end': 'Tugash',
    'member.visitsLeft': 'Qolgan tashrif',
    'member.freezes': 'Muzlatilgan',

    // Member Form
    'reg.header': 'Yangi mijoz qo\'shish',
    'reg.registerBtn': 'Mijozni qo\'shish',
    'reg.daysShort': 'kun',
    'reg.visitsShort': 'tashrif',
    'reg.unlimitedVisits': 'Cheksiz tashrif',
    'reg.paymentType': 'To\'lov turi',
    'reg.step1': 'Asosiy',
    'reg.step2': 'Rasm',
    'reg.step3': 'Obuna',
    'reg.step4': 'Tayyor',
    'reg.fullName': 'Ism-sharif',
    'reg.phone': 'Telefon raqam',
    'reg.devId': 'Qurilma ID',
    'reg.devIdAuto': '(bo\'sh bo\'lsa avto beriladi)',
    'reg.faceInfo': 'Ro\'yxatdan o\'tgandan so\'ng, yuz rasmi avtomatik ravishda turniketga ISAPI orqali yuboriladi.',
    'reg.uploadTitle': 'Yuz rasmini yuklang yoki kameraga tushing.',
    'reg.uploadBtn': 'Fayl yuklash',
    'reg.webcamBtn': 'Kameraga tushish',
    'reg.changePhoto': 'Rasmni o\'zgartirish',
    'reg.clickUpload': 'Yuklash uchun bosing',
    'reg.photoOpt': 'Rasm ixtiyoriy — keyinroq profil orqali qo\'shishingiz ham mumkin.',
    'reg.choosePlan': 'Obunani tanlang va kerak bo\'lsa chegirma bering.',
    'reg.selectTariff': 'Ta\'rifni tanlang',
    'reg.noSub': 'Obunasiz',
    'reg.assignLater': 'Keyinroq profildan qo\'shish',
    'reg.startDate': 'Boshlanish sanasi',
    'reg.discount': 'Chegirma',
    'reg.none': 'Yo\'q',
    'reg.tPrice': 'Ta\'rif narxi',
    'reg.toPay': 'To\'lov',
    'reg.ends': 'Tugaydi:',
    'reg.success': 'Muvaffaqiyatli!',
    'reg.successMsg': 'qo\'shildi.',
    'reg.subAssigned': 'Obuna biriktirildi',
    'reg.faceSynced': 'Yuz rasmi turniketga yuborildi',
    'reg.photoSaved': 'Rasm biriktirildi',
    'reg.viewProfile': 'Profilni ko\'rish',
    'reg.registering': 'Saqlanmoqda...'
  }
};

export type DictionaryKey = keyof typeof dictionary.en;

interface LangContextType {
  lang: Lang;
  toggleLang: () => void;
  t: (key: DictionaryKey) => string;
}

const LangContext = createContext<LangContextType>({
  lang: 'en',
  toggleLang: () => {},
  t: (key) => dictionary.en[key]
});

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLang] = useState<Lang>('uz');
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    const saved = localStorage.getItem('gym_lang') as Lang;
    if (saved === 'en' || saved === 'uz') setLang(saved);
  }, []);

  const toggleLang = () => {
    const next = lang === 'en' ? 'uz' : 'en';
    setLang(next);
    localStorage.setItem('gym_lang', next);
  };

  const t = (key: DictionaryKey): string => {
    if (!mounted) return (dictionary.uz as Record<string, string>)[key] || key; // Pre-render with Uzbek
    return (dictionary[lang] as Record<string, string>)[key] || (dictionary.en as Record<string, string>)[key] || key;
  };

  return (
    <LangContext.Provider value={{ lang, toggleLang, t }}>
      {children}
    </LangContext.Provider>
  );
}

export const useLanguage = () => useContext(LangContext);
