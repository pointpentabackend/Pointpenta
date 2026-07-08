// UI-chrome translations for Point Penta.
// Keys mirror /app/frontend/src/lib/strings.js.
// Content strings (property titles, area descriptions, journal, listings)
// are translated on the backend via /api/admin/translate and served through ?lang= .

export const LANGS = [
  { code: "en", label: "English", nativeLabel: "English", dir: "ltr", flag: "🇬🇧" },
  { code: "ar", label: "Arabic",  nativeLabel: "العربية", dir: "rtl", flag: "🇦🇪" },
  { code: "ru", label: "Russian", nativeLabel: "Русский", dir: "ltr", flag: "🇷🇺" },
  { code: "zh", label: "Chinese", nativeLabel: "中文",    dir: "ltr", flag: "🇨🇳" },
  { code: "fr", label: "French",  nativeLabel: "Français", dir: "ltr", flag: "🇫🇷" },
  { code: "ja", label: "Japanese", nativeLabel: "日本語",  dir: "ltr", flag: "🇯🇵" },
  { code: "ko", label: "Korean",  nativeLabel: "한국어",  dir: "ltr", flag: "🇰🇷" },
];

export const STRINGS = {
  en: {
    brand: "Point Penta", tagline: "The address is everything.",
    nav: { buy: "Buy", rent: "Rent", projects: "Projects", map: "Map", communities: "Communities", developers: "Developers", services: "Services", journal: "Journal", team: "Team", favorites: "Favourites", compare: "Compare", valuation: "Free valuation", enquire: "Enquire" },
    cta: { viewAll: "View all mandates", scheduleViewing: "Book a viewing", whatsapp: "Chat on WhatsApp", saveSearch: "Save this search", addToCompare: "Add to compare", inCompare: "In compare", save: "Save", saved: "Saved", enquire: "Enquire", callAgent: "Call the advisor", search: "Search", loadMore: "Load more" },
    home: { hero1: "The address", hero2: "is everything.", intro: "A boutique Dubai brokerage curating residential, off-plan and commercial mandates for private owners, investors and international families.", searchPlaceholder: "Search by community, developer or reference…", statMandates: "Live mandates", statCommunities: "Communities", statAdvisors: "Advisors", statYears: "Years in Dubai" },
    common: { any: "Any", allCommunities: "All communities", allDevelopers: "All developers", offPlan: "Off-plan", ready: "Ready", underConstruction: "Under construction", completed: "Completed", bedrooms: "bedrooms", bathrooms: "bathrooms", sqft: "sqft", from: "from", perYear: "/ year", perMonth: "/ month", priceMin: "Price min", priceMax: "Price max", clearFilters: "Clear filters", filters: "Filters", showOnMap: "Show on map", loading: "Loading…", noResults: "No results — try widening your filters." },
    forms: { name: "Full name", email: "Email", phone: "Phone", message: "Message", submit: "Send enquiry", thanks: "Thanks — your enquiry is with our advisors. We will reply within a few hours." },
    footer: { copyright: "© {year} Point Penta Real Estate LLC. RERA ORN 12345.", rights: "All rights reserved.", tagline: "Boutique Dubai brokerage. Curated residential, off-plan and commercial mandates.", quickLinks: "Point Penta", contact: "Contact", legal: "Legal", privacy: "Privacy", terms: "Terms" },
    lang: { switchLabel: "Language" },
  },

  ar: {
    brand: "بوينت بنتا", tagline: "العنوان هو كل شيء.",
    nav: { buy: "شراء", rent: "إيجار", projects: "المشاريع", map: "الخريطة", communities: "المجتمعات", developers: "المطورون", services: "الخدمات", journal: "المدونة", team: "الفريق", favorites: "المفضلة", compare: "مقارنة", valuation: "تقييم مجاني", enquire: "استفسر" },
    cta: { viewAll: "عرض جميع العقارات", scheduleViewing: "احجز معاينة", whatsapp: "تواصل عبر واتساب", saveSearch: "حفظ هذا البحث", addToCompare: "أضف للمقارنة", inCompare: "في المقارنة", save: "حفظ", saved: "محفوظ", enquire: "استفسر", callAgent: "اتصل بالمستشار", search: "بحث", loadMore: "المزيد" },
    home: { hero1: "العنوان", hero2: "هو كل شيء.", intro: "شركة وساطة عقارية متخصصة في دبي، نقدّم عقارات سكنية وتجارية ومشاريع قيد الإنشاء لأصحاب العقارات الخاصة والمستثمرين والعائلات الدولية.", searchPlaceholder: "ابحث بالمنطقة أو المطور أو الرقم المرجعي…", statMandates: "عقارات معروضة", statCommunities: "مجتمعات", statAdvisors: "مستشارون", statYears: "سنوات في دبي" },
    common: { any: "أي", allCommunities: "جميع المجتمعات", allDevelopers: "جميع المطورين", offPlan: "قيد التطوير", ready: "جاهز", underConstruction: "قيد الإنشاء", completed: "مكتمل", bedrooms: "غرف نوم", bathrooms: "حمامات", sqft: "قدم مربع", from: "ابتداءً من", perYear: "/ سنويًا", perMonth: "/ شهريًا", priceMin: "السعر الأدنى", priceMax: "السعر الأعلى", clearFilters: "مسح الفلاتر", filters: "الفلاتر", showOnMap: "إظهار على الخريطة", loading: "جاري التحميل…", noResults: "لا توجد نتائج — جرب توسيع نطاق الفلاتر." },
    forms: { name: "الاسم الكامل", email: "البريد الإلكتروني", phone: "الهاتف", message: "الرسالة", submit: "إرسال الاستفسار", thanks: "شكرًا — تم استلام استفسارك، وسيتواصل معك مستشارونا خلال ساعات." },
    footer: { copyright: "© {year} بوينت بنتا العقارية ذ.م.م. رقم رخصة RERA 12345.", rights: "جميع الحقوق محفوظة.", tagline: "وساطة عقارية متخصصة في دبي. عقارات سكنية وتجارية ومشاريع قيد الإنشاء منتقاة بعناية.", quickLinks: "بوينت بنتا", contact: "تواصل", legal: "قانوني", privacy: "الخصوصية", terms: "الشروط" },
    lang: { switchLabel: "اللغة" },
  },

  ru: {
    brand: "Point Penta", tagline: "Адрес — это всё.",
    nav: { buy: "Купить", rent: "Аренда", projects: "Проекты", map: "Карта", communities: "Районы", developers: "Застройщики", services: "Услуги", journal: "Журнал", team: "Команда", favorites: "Избранное", compare: "Сравнение", valuation: "Бесплатная оценка", enquire: "Связаться" },
    cta: { viewAll: "Все объекты", scheduleViewing: "Записаться на просмотр", whatsapp: "Написать в WhatsApp", saveSearch: "Сохранить поиск", addToCompare: "К сравнению", inCompare: "В сравнении", save: "Сохранить", saved: "Сохранено", enquire: "Связаться", callAgent: "Позвонить консультанту", search: "Поиск", loadMore: "Показать ещё" },
    home: { hero1: "Адрес —", hero2: "это всё.", intro: "Бутиковое агентство недвижимости в Дубае, предлагающее эксклюзивные жилые, инвестиционные и коммерческие объекты для частных владельцев, инвесторов и международных семей.", searchPlaceholder: "Район, застройщик или номер объекта…", statMandates: "Объектов в продаже", statCommunities: "Районов", statAdvisors: "Консультантов", statYears: "Лет в Дубае" },
    common: { any: "Любой", allCommunities: "Все районы", allDevelopers: "Все застройщики", offPlan: "На стадии проекта", ready: "Готов к заселению", underConstruction: "Строится", completed: "Завершён", bedrooms: "спальни", bathrooms: "ванные", sqft: "кв. фут", from: "от", perYear: "/ год", perMonth: "/ месяц", priceMin: "Цена от", priceMax: "Цена до", clearFilters: "Очистить фильтры", filters: "Фильтры", showOnMap: "На карте", loading: "Загрузка…", noResults: "Ничего не найдено — попробуйте расширить фильтры." },
    forms: { name: "Имя и фамилия", email: "E-mail", phone: "Телефон", message: "Сообщение", submit: "Отправить заявку", thanks: "Спасибо — ваша заявка передана консультанту. Мы свяжемся в течение нескольких часов." },
    footer: { copyright: "© {year} Point Penta Real Estate LLC. RERA ORN 12345.", rights: "Все права защищены.", tagline: "Бутиковое агентство недвижимости в Дубае. Эксклюзивные жилые, инвестиционные и коммерческие объекты.", quickLinks: "Point Penta", contact: "Контакты", legal: "Юридическое", privacy: "Приватность", terms: "Условия" },
    lang: { switchLabel: "Язык" },
  },

  zh: {
    brand: "Point Penta", tagline: "地址即一切。",
    nav: { buy: "购买", rent: "租赁", projects: "楼盘", map: "地图", communities: "社区", developers: "开发商", services: "服务", journal: "资讯", team: "团队", favorites: "收藏", compare: "对比", valuation: "免费估值", enquire: "咨询" },
    cta: { viewAll: "查看所有房源", scheduleViewing: "预约看房", whatsapp: "WhatsApp 咨询", saveSearch: "保存搜索", addToCompare: "加入对比", inCompare: "已在对比", save: "收藏", saved: "已收藏", enquire: "咨询", callAgent: "联系顾问", search: "搜索", loadMore: "加载更多" },
    home: { hero1: "地址", hero2: "即一切。", intro: "Point Penta 是一家扎根迪拜的精品房产经纪机构,为私人业主、投资人和国际家庭甄选高端住宅、期房与商业物业。", searchPlaceholder: "按社区、开发商或编号搜索…", statMandates: "在售房源", statCommunities: "覆盖社区", statAdvisors: "资深顾问", statYears: "扎根迪拜" },
    common: { any: "不限", allCommunities: "所有社区", allDevelopers: "所有开发商", offPlan: "期房", ready: "现房", underConstruction: "在建", completed: "已完工", bedrooms: "卧室", bathrooms: "卫浴", sqft: "平方英尺", from: "起价", perYear: "/ 年", perMonth: "/ 月", priceMin: "最低价格", priceMax: "最高价格", clearFilters: "清除筛选", filters: "筛选", showOnMap: "地图上显示", loading: "加载中…", noResults: "暂无结果 — 请放宽筛选条件。" },
    forms: { name: "姓名", email: "电子邮箱", phone: "电话", message: "留言", submit: "发送咨询", thanks: "感谢您的咨询,我们的顾问将在数小时内与您联系。" },
    footer: { copyright: "© {year} Point Penta 房产经纪公司。RERA 牌照 12345。", rights: "版权所有。", tagline: "扎根迪拜的精品房产经纪机构。甄选高端住宅、期房与商业物业。", quickLinks: "Point Penta", contact: "联系", legal: "法律", privacy: "隐私政策", terms: "使用条款" },
    lang: { switchLabel: "语言" },
  },

  fr: {
    brand: "Point Penta", tagline: "L'adresse fait tout.",
    nav: { buy: "Acheter", rent: "Louer", projects: "Projets", map: "Carte", communities: "Quartiers", developers: "Promoteurs", services: "Services", journal: "Journal", team: "Équipe", favorites: "Favoris", compare: "Comparer", valuation: "Estimation gratuite", enquire: "Nous contacter" },
    cta: { viewAll: "Voir tous les biens", scheduleViewing: "Réserver une visite", whatsapp: "Discuter sur WhatsApp", saveSearch: "Enregistrer la recherche", addToCompare: "Ajouter à la comparaison", inCompare: "Dans la comparaison", save: "Enregistrer", saved: "Enregistré", enquire: "Nous contacter", callAgent: "Appeler le conseiller", search: "Rechercher", loadMore: "Voir plus" },
    home: { hero1: "L'adresse", hero2: "fait tout.", intro: "Point Penta est une agence immobilière boutique basée à Dubaï, spécialisée dans les biens résidentiels, sur plan et commerciaux, pour propriétaires privés, investisseurs et familles internationales.", searchPlaceholder: "Quartier, promoteur ou référence…", statMandates: "Biens à la vente", statCommunities: "Quartiers", statAdvisors: "Conseillers", statYears: "Années à Dubaï" },
    common: { any: "Tous", allCommunities: "Tous les quartiers", allDevelopers: "Tous les promoteurs", offPlan: "Sur plan", ready: "Livré", underConstruction: "En construction", completed: "Livré", bedrooms: "chambres", bathrooms: "salles de bain", sqft: "pi²", from: "à partir de", perYear: "/ an", perMonth: "/ mois", priceMin: "Prix min.", priceMax: "Prix max.", clearFilters: "Effacer les filtres", filters: "Filtres", showOnMap: "Voir sur la carte", loading: "Chargement…", noResults: "Aucun résultat — élargissez vos filtres." },
    forms: { name: "Nom complet", email: "E-mail", phone: "Téléphone", message: "Message", submit: "Envoyer la demande", thanks: "Merci — votre demande a été transmise. Un conseiller vous répondra dans les prochaines heures." },
    footer: { copyright: "© {year} Point Penta Real Estate LLC. RERA ORN 12345.", rights: "Tous droits réservés.", tagline: "Agence immobilière boutique à Dubaï. Sélection de biens résidentiels, sur plan et commerciaux.", quickLinks: "Point Penta", contact: "Contact", legal: "Mentions légales", privacy: "Confidentialité", terms: "CGU" },
    lang: { switchLabel: "Langue" },
  },

  ja: {
    brand: "Point Penta", tagline: "住所こそすべて。",
    nav: { buy: "購入", rent: "賃貸", projects: "プロジェクト", map: "マップ", communities: "エリア", developers: "デベロッパー", services: "サービス", journal: "ジャーナル", team: "チーム", favorites: "お気に入り", compare: "比較", valuation: "無料査定", enquire: "お問い合わせ" },
    cta: { viewAll: "すべての物件を見る", scheduleViewing: "内覧を予約", whatsapp: "WhatsApp で相談", saveSearch: "この検索を保存", addToCompare: "比較に追加", inCompare: "比較中", save: "保存", saved: "保存済み", enquire: "お問い合わせ", callAgent: "アドバイザーに電話", search: "検索", loadMore: "さらに見る" },
    home: { hero1: "住所こそ", hero2: "すべて。", intro: "Point Penta はドバイのブティック不動産ブローカーです。プライベートオーナー、投資家、そしてグローバル家族のために、住宅・オフプラン・商業物件を厳選してご紹介します。", searchPlaceholder: "エリア、デベロッパー、または物件番号で検索…", statMandates: "販売中の物件", statCommunities: "エリア", statAdvisors: "アドバイザー", statYears: "ドバイでの実績" },
    common: { any: "指定なし", allCommunities: "すべてのエリア", allDevelopers: "すべてのデベロッパー", offPlan: "オフプラン", ready: "即入居可", underConstruction: "建設中", completed: "完成", bedrooms: "ベッドルーム", bathrooms: "バスルーム", sqft: "sqft", from: "〜より", perYear: "/ 年", perMonth: "/ 月", priceMin: "最低価格", priceMax: "最高価格", clearFilters: "フィルターをクリア", filters: "フィルター", showOnMap: "地図で見る", loading: "読み込み中…", noResults: "該当なし — フィルターを広げてお試しください。" },
    forms: { name: "お名前", email: "メールアドレス", phone: "電話番号", message: "メッセージ", submit: "問い合わせを送信", thanks: "ありがとうございます。アドバイザーが数時間以内にご連絡いたします。" },
    footer: { copyright: "© {year} Point Penta Real Estate LLC. RERA ORN 12345.", rights: "無断複写・転載を禁じます。", tagline: "ドバイのブティック不動産ブローカー。厳選された住宅・オフプラン・商業物件。", quickLinks: "Point Penta", contact: "お問い合わせ", legal: "法的情報", privacy: "プライバシー", terms: "利用規約" },
    lang: { switchLabel: "言語" },
  },

  ko: {
    brand: "Point Penta", tagline: "주소가 전부입니다.",
    nav: { buy: "구매", rent: "임대", projects: "프로젝트", map: "지도", communities: "커뮤니티", developers: "개발사", services: "서비스", journal: "저널", team: "팀", favorites: "관심 목록", compare: "비교", valuation: "무료 감정", enquire: "문의하기" },
    cta: { viewAll: "모든 매물 보기", scheduleViewing: "방문 예약", whatsapp: "WhatsApp 상담", saveSearch: "검색 저장", addToCompare: "비교에 추가", inCompare: "비교 중", save: "저장", saved: "저장됨", enquire: "문의하기", callAgent: "어드바이저에게 전화", search: "검색", loadMore: "더 보기" },
    home: { hero1: "주소가", hero2: "전부입니다.", intro: "Point Penta는 두바이에 기반을 둔 부티크 부동산 브로커리지입니다. 개인 소유주, 투자자, 국제 가족을 위한 엄선된 주거·오프플랜·상업 매물을 제공합니다.", searchPlaceholder: "커뮤니티, 개발사 또는 매물 번호…", statMandates: "현재 매물", statCommunities: "커뮤니티", statAdvisors: "어드바이저", statYears: "두바이 경력" },
    common: { any: "전체", allCommunities: "모든 커뮤니티", allDevelopers: "모든 개발사", offPlan: "오프플랜", ready: "입주 가능", underConstruction: "공사 중", completed: "완공", bedrooms: "침실", bathrooms: "욕실", sqft: "sqft", from: "부터", perYear: "/ 년", perMonth: "/ 월", priceMin: "최저 가격", priceMax: "최고 가격", clearFilters: "필터 초기화", filters: "필터", showOnMap: "지도에서 보기", loading: "불러오는 중…", noResults: "결과가 없습니다 — 필터를 확장해 보세요." },
    forms: { name: "성함", email: "이메일", phone: "전화번호", message: "메시지", submit: "문의 보내기", thanks: "감사합니다 — 저희 어드바이저가 몇 시간 안에 연락드리겠습니다." },
    footer: { copyright: "© {year} Point Penta Real Estate LLC. RERA ORN 12345.", rights: "All rights reserved.", tagline: "두바이의 부티크 부동산 브로커리지. 엄선된 주거·오프플랜·상업 매물.", quickLinks: "Point Penta", contact: "문의", legal: "법적 고지", privacy: "개인정보", terms: "이용약관" },
    lang: { switchLabel: "언어" },
  },
};
