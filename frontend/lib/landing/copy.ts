export type Lang = "ar" | "fr" | "en";
export const PATH: Record<Lang, string> = { ar: "/", fr: "/fr", en: "/en" };
/** Language codes for the browser and screen readers. `aeb` is Tunisian Arabic. */
export const HTML_LANG: Record<Lang, string> = { ar: "aeb", fr: "fr", en: "en" };
export const LANG_NAME: Record<Lang, string> = { ar: "تونسي", fr: "Français", en: "English" };

type Block = { title: string; text: string };
export type Copy = {
  meta: Block;
  nav: { languages: string; skip: string; start: string; links: [string, string][] };
  hero: Block & { watch: string; tryBoard: string; start: string; resume: string; note: string; hear: string };
  demo: Block & { video: string; sentence: string; empty: string; speak: string; erase: string; pages: string; };
  who: { title: string; text: string; forTitle: string; for: string[]; not: string };
  does: { title: string; items: Record<"talk" | "day" | "play" | "stories" | "photos", Block> };
  show: Block & { note: string };
  start: { title: string; steps: Block[] };
  ai: Block & { steps: Block[]; goal: string; approve: string; change: string; limits: string };
  privacy: { title: string; phone: Block; server: Block; never: Block };
  research: { title: string; items: { text: string; source: string; href: string }[]; note: string };
  faq: { title: string; items: [string, string][] };
  partners: { title: string; text: string; items: Block[]; contact: string; soon: string };
  team: Block;
  end: Block;
  foot: string;
};

const STUDIES = {
  millar: { source: "Millar, Light & Schlosser, 2006", href: "https://pubmed.ncbi.nlm.nih.gov/16671842/" },
  schlosser: { source: "Schlosser & Wendt, 2008", href: "https://pubmed.ncbi.nlm.nih.gov/18663107/" },
  knight: { source: "Knight, Sartini & Spriggs, 2015", href: "https://link.springer.com/article/10.1007/s10803-014-2201-z" },
};

const ar: Copy = {
  meta: { title: "فهم، صوت لكلّ صغير", text: "لوحة كلام بالدارجة التونسية للصغار اللي يتكلّمو شويّة ولا ما يتكلّموش." },
  nav: {
    languages: "اللغة",
    skip: "امشي للمحتوى",
    start: "نبداو",
    links: [
      ["#board", "جرّب"],
      ["#inside", "شنوّة فيه"],
      ["#privacy", "المعلومات متاعكم"],
      ["#questions", "أسئلة"],
      ["#partners", "للأخصائيين والشركاء"],
    ],
  },
  hero: {
    title: "صوت لكلّ صغير، بالدارجة متاعنا",
    text: "يمسّ التصويرة، والتليفون يحكي في بلاصتو.",
    watch: "شوف الفيديو",
    tryBoard: "جرّب اللوحة",
    start: "نبداو",
    resume: "كمّل من وين وقفت",
    note: "بلا حساب. 5 دقايق برك.",
    hear: "اسمع الجملة",
  },
  demo: {
    title: "مسّ تصويرة واسمع",
    text: "هاذي اللوحة اللي يستعملها صغيركم. ركّب جملة، ومبعد مسّ الزرّ الأخضر باش تسمعها كاملة.",
    video: "فيديو على فهم",
    sentence: "الجملة",
    empty: "الجملة تظهر هنا",
    speak: "احكي",
    erase: "امسح",
    pages: "صفحات الكلمات",
  },
  who: {
    title: "يفهم أكثر ملّي ينجّم يقول",
    text: "برشا صغار يعرفو شنوّة يحبّو، أما الكلمة ما تخرجش. فهم يعطيهم طريقة باش يقولوها، بالكلام اللي يسمعوه في الدار.",
    forTitle: "فهم للصغار اللي",
    for: ["عمرهم تقريبا بين 3 و12 سنة", "يتكلّمو شويّة ولا ما يتكلّموش", "يعرفو التصاور وينجّمو يمسّو الشاشة"],
    not: "ينجّم يعاون صغار عندهم توحّد، متلازمة داون، شلل دماغي ولا صعوبة كبيرة في الكلام. فهم ما يعوّضش أخصائي النطق.",
  },
  does: {
    title: "شنوّة يلقى صغيركم",
    items: {
      talk: { title: "نحكي", text: "158 كلمة بالتصاور. كل كلمة تقعد ديما في بلاصتها، باش يدّو تحفظها." },
      day: { title: "نهاري", text: "خطوات الصباح والليل: شنوّة توّا، وشنوّة مبعد." },
      play: { title: "نلعب", text: "يلقى التصويرة. كان غلط مرّتين، الجواب يظهر وحدو. ما فمّاش «خسرت»." },
      stories: { title: "حكاياتي", text: "حكايات قصيرة على الطبيب، القسم وغسيل السنّين، تتقرا بالصوت." },
      photos: { title: "تصاوري", text: "صوّر الكوجينة ولا البيت، وحطّ الكلمات فوق الحاجات." },
    },
  },
  show: {
    title: "ورّيني الكاس",
    text: "صغيركم يورّي الحاجة للكاميرا، والتليفون يعرفها ويقول اسمها. توّا يعرف 8 حاجات: كاس، دبدوب، كورة، تفّاحة، بنانة، بردقان، كسكروت وبيتزا.",
    note: "الكاميرا مسكّرة حتّى تحلّوها إنتوما. التصاور ما يتسجّلوش وما يخرجوش من التليفون.",
  },
  start: {
    title: "كيفاش تبداو",
    steps: [
      { title: "احكيولنا على صغيركم", text: "كيفاش يتكلّم، كيفاش يمسّ الشاشة، وشنوّة يحبّ. فهم يقترح عليكم لوحة على قياسو." },
      { title: "خلّيو اللوحة قريبة", text: "في الماكلة، في اللعب، في الكرهبة. وكي تحكيو معاه، مسّو الكلمات إنتوما زادة." },
      { title: "شوفو شنوّة قال", text: "كل جمعة تلقاو الكلمات اللي استعملها وأطول جملة ركّبها. تنجّمو تورّيوها لأخصائي النطق." },
    ],
  },
  ai: {
    title: "الذكاء الاصطناعي يحضّر، وإنتوما تقرّرو",
    text: "اكتبو هدف واحد بكلامكم. فهم يحضّر حكاية، كلمات وتمارين على قياس صغيركم.",
    goal: "تطلب الماء بالكلام",
    steps: [
      { title: "تكتبو الهدف", text: "جملة وحدة تكفي." },
      { title: "فهم يحضّر", text: "دقيقة ولا زوز. قواعد ثابتة تثبّت في الخدمة قبل ما توصلكم." },
      { title: "تقراو وتقرّرو", text: "توافقو، تبدّلو، ولا ترفضو." },
      { title: "توصل للصغير", text: "كان بعد ما توافقو إنتوما." },
    ],
    approve: "موافق، حطّها",
    change: "بدّل فيها حاجة",
    limits: "الذكاء الاصطناعي ينجّم يغلط، على هذا اقراو كل شي قبل ما توافقو. الأهداف يلزمهم حساب وأنترنات.",
  },
  privacy: {
    title: "المعلومات متاعكم",
    phone: { title: "يقعدو في التليفون", text: "أجوبة الصحّة، الحساسية، التصاور والكود." },
    server: { title: "يمشيو للسيرفر، كان عندكم حساب برك", text: "الاسم، عام الولادة، ولد ولا بنت، مستوى الكلام وعدد التصاور، الكلمات اللي يمسّهم، والأهداف اللي تكتبوهم. الهدف يقراه الذكاء الاصطناعي، على هذا ما تكتبوش فيه الاسم ولا حاجات على المرض." },
    never: { title: "ما نعملوهش", text: "ما نسجّلوش صوت صغيركم، وما نحاولوش نعرفو إحساسو من وجهو." },
  },
  research: {
    title: "شنوّة يقولو الدراسات",
    items: [
      { text: "في 27 حالة تبعوها الباحثين، حتّى واحد ما نقص كلامو كي استعمل وسيلة تواصل أخرى. 89% زاد كلامهم، والزيادة في الأغلب صغيرة.", ...STUDIES.millar },
      { text: "عند الصغار اللي عندهم توحّد، الوسائل هاذي ما توقّفش الكلام. الزيادة موجودة أما صغيرة، وتتبدّل من صغير لصغير.", ...STUDIES.schlosser },
      { text: "برنامج النهار بالتصاور طريقة مثبتة للناس اللي عندهم توحّد، خاصّة كي يكون معاها تعليم منظّم.", ...STUDIES.knight },
    ],
    note: "الدراسات هاذم على وسائل كيما فهم، موش على فهم بيدو. فهم مازال ما تجرّبش في دراسة طبّية.",
  },
  faq: {
    title: "أسئلة الوالدين",
    items: [
      ["اللوحة تخلّيه ما يتكلّمش؟", "لا. الدراسات ما لقاوش اللي اللوحة توقّف الكلام. خلّيه يستعمل الزوز."],
      ["تخدم بلا أنترنات؟", "إيه، بعد ما تحلّو التطبيق أوّل مرّة بالأنترنات وتكمّلو الأسئلة. الأهداف والكلمات الجديدة يلزمهم أنترنات."],
      ["شنوّة التليفون اللي يلزم؟", "تليفون ولا تابلات، من المتصفّح. تنجّمو تزيدوه للشاشة كيما أي تطبيق."],
      ["بقدّاش؟", "بلاش. ما فمّا شي يتخلّص في التطبيق."],
      ["الصوت متاع شكون؟", "صوت مرا تونسية، معمول بالكمبيوتر."],
      ["صغيري يضغط على كل شي. عادي؟", "عادي برشا. هكّا يكتشف شنوة تعمل كل تصويرة. جاوبو كيما كان قصدها."],
      ["فهم يعوّض الأخصائي؟", "لا. هو يعاون في الدار. كان عندكم سؤال على صحّة صغيركم، اسألو الطبيب ولا أخصائي النطق."],
    ],
  },
  partners: {
    title: "للأخصائيين، المراكز والشركاء",
    text: "فهم مازال في أوّلو، ونحبّو نكمّلوه مع الناس اللي يخدمو مع الصغار كل يوم.",
    items: [
      { title: "أخصائيين النطق", text: "راجعو معانا الكلمات، التصاور والحكايات. فضاء للأخصائي فيه برشا صغار مازال ما حضرش." },
      { title: "مراكز وجمعيات", text: "جرّبو فهم مع عايلات عندكم، وقولولنا شنوّة يخدم وشنوّة لا." },
      { title: "مموّلين", text: "عاونونا باش يقعد بلاش للعايلات، ونجرّبوه بطريقة جدّية." },
    ],
    contact: "احكيو معانا",
    soon: "عنوان التواصل يجي قريب",
  },
  team: { title: "شكون ورا فهم", text: "فريق من ستّة، بدا فهم في ديسمبر 2026 في هاكاثون على الذكاء الاصطناعي والإدماج." },
  end: { title: "أوّل كلمة تنجّم تكون اليوم", text: "ما يلزمش حساب باش تجرّبو." },
  foot: "فهم يعاون على التواصل. موش تشخيص وموش دواء.",
};

const fr: Copy = {
  meta: { title: "Fahm, une voix pour chaque enfant", text: "Un tableau de communication en derja tunisienne pour les enfants qui parlent peu ou pas du tout." },
  nav: {
    languages: "Langue",
    skip: "Aller au contenu",
    start: "Commencer",
    links: [
      ["#board", "Essayer"],
      ["#inside", "Dans l’app"],
      ["#privacy", "Vos données"],
      ["#questions", "Questions"],
      ["#partners", "Professionnels"],
    ],
  },
  hero: {
    title: "Une voix pour chaque enfant, dans notre derja",
    text: "Il touche une image, et le téléphone parle à sa place.",
    watch: "Voir la vidéo",
    tryBoard: "Essayer le tableau",
    start: "Commencer",
    resume: "Reprendre",
    note: "Sans compte. 5 minutes suffisent. L’app est en derja.",
    hear: "Écouter la phrase",
  },
  demo: {
    title: "Touchez une image, écoutez",
    text: "C’est le tableau que votre enfant utilise. Composez une phrase, puis touchez le bouton vert pour l’entendre en entier.",
    video: "Vidéo de présentation de Fahm",
    sentence: "La phrase",
    empty: "La phrase apparaît ici",
    speak: "Dire la phrase",
    erase: "Effacer",
    pages: "Pages de mots",
  },
  who: {
    title: "Il comprend plus qu’il ne peut dire",
    text: "Beaucoup d’enfants savent ce qu’ils veulent, mais le mot ne sort pas. Fahm leur donne un moyen de le dire, dans la langue qu’ils entendent à la maison.",
    forTitle: "Fahm est pour les enfants qui",
    for: ["ont environ 3 à 12 ans", "parlent peu ou pas du tout", "reconnaissent les images et peuvent toucher l’écran"],
    not: "Il peut aider des enfants avec autisme, trisomie 21, paralysie cérébrale ou trouble sévère de la parole. Fahm ne remplace pas l’orthophoniste.",
  },
  does: {
    title: "Ce que votre enfant y trouve",
    items: {
      talk: { title: "Parler", text: "158 mots en images. Chaque mot garde toujours sa place, pour que la main l’apprenne." },
      day: { title: "Ma journée", text: "Les étapes du matin et du soir : maintenant, et après." },
      play: { title: "Jouer", text: "Trouver la bonne image. Après deux erreurs, la réponse apparaît. Il n’y a jamais de « perdu »." },
      stories: { title: "Mes histoires", text: "De courtes histoires sur le médecin, la classe ou les dents, lues à voix haute." },
      photos: { title: "Mes photos", text: "Photographiez la cuisine ou la chambre, et posez les mots sur les objets." },
    },
  },
  show: {
    title: "Montre-moi le verre",
    text: "L’enfant montre un objet à la caméra, le téléphone le reconnaît et dit son nom. Il connaît 8 objets pour l’instant : verre, ours en peluche, ballon, pomme, banane, orange, sandwich et pizza.",
    note: "La caméra reste éteinte tant que vous ne l’activez pas. Les images ne sont pas enregistrées et ne quittent pas le téléphone.",
  },
  start: {
    title: "Comment commencer",
    steps: [
      { title: "Parlez-nous de votre enfant", text: "Comment il parle, comment il touche l’écran, ce qu’il aime. Fahm propose un tableau à sa mesure." },
      { title: "Gardez le tableau à portée de main", text: "À table, pendant le jeu, en voiture. Touchez aussi les mots quand vous lui parlez." },
      { title: "Voyez ce qu’il a dit", text: "Chaque semaine : les mots utilisés et sa plus longue phrase. Vous pouvez les montrer à l’orthophoniste." },
    ],
  },
  ai: {
    title: "L’IA prépare, vous décidez",
    text: "Écrivez un seul objectif, avec vos mots. Fahm prépare une histoire, des mots et des exercices pour votre enfant.",
    goal: "Demander de l’eau avec des mots",
    steps: [
      { title: "Vous écrivez l’objectif", text: "Une phrase suffit." },
      { title: "Fahm prépare", text: "Une ou deux minutes. Des règles fixes vérifient le résultat avant vous." },
      { title: "Vous lisez et décidez", text: "Accepter, modifier ou refuser." },
      { title: "L’enfant le reçoit", text: "Seulement après votre accord." },
    ],
    approve: "D’accord, ajouter",
    change: "Modifier quelque chose",
    limits: "L’IA peut se tromper : lisez tout avant d’accepter. Les objectifs demandent un compte et une connexion.",
  },
  privacy: {
    title: "Vos données",
    phone: { title: "Restent sur le téléphone", text: "Les réponses de santé, les allergies, les photos et le code." },
    server: { title: "Vont sur le serveur, seulement avec un compte", text: "Le prénom, l’année de naissance, fille ou garçon, le niveau de parole et le nombre d’images, les mots touchés et les objectifs que vous écrivez. L’IA lit l’objectif : n’y mettez ni nom ni information de santé." },
    never: { title: "Ce que nous ne faisons pas", text: "Nous n’enregistrons pas la voix de votre enfant et nous n’essayons pas de lire ses émotions sur son visage." },
  },
  research: {
    title: "Ce que dit la recherche",
    items: [
      { text: "Sur 27 cas suivis, aucun enfant ou adulte n’a perdu de parole avec un autre moyen de communication. 89 % ont progressé, le plus souvent modestement.", ...STUDIES.millar },
      { text: "Chez les enfants autistes, ces outils ne freinent pas la parole. Les progrès existent, mais ils sont petits et varient d’un enfant à l’autre.", ...STUDIES.schlosser },
      { text: "Les emplois du temps en images sont une pratique fondée sur des preuves dans l’autisme, surtout avec un enseignement structuré.", ...STUDIES.knight },
    ],
    note: "Ces études portent sur des outils du même type, pas sur Fahm. Fahm n’a pas encore été testé dans une étude clinique.",
  },
  faq: {
    title: "Questions de parents",
    items: [
      ["Le tableau va-t-il l’empêcher de parler ?", "Non. Les études n’ont pas trouvé que ces tableaux freinent la parole. Laissez-le utiliser les deux."],
      ["Est-ce que ça marche sans internet ?", "Oui, après une première ouverture avec internet et les questions du début. Les objectifs et les nouveaux mots demandent une connexion."],
      ["Sur quel téléphone ?", "Téléphone ou tablette, depuis le navigateur. Vous pouvez l’ajouter à l’écran d’accueil comme une application."],
      ["Combien ça coûte ?", "C’est gratuit. Il n’y a rien à payer dans l’application."],
      ["À qui est la voix ?", "C’est une voix de femme tunisienne, créée par ordinateur."],
      ["Mon enfant appuie sur tout. C’est normal ?", "Tout à fait. Il découvre ce que fait chaque image. Répondez-lui comme s’il l’avait voulu."],
      ["Fahm remplace-t-il l’orthophoniste ?", "Non, il aide à la maison. Pour toute question de santé, parlez à un médecin ou à un orthophoniste."],
    ],
  },
  partners: {
    title: "Orthophonistes, centres et partenaires",
    text: "Fahm débute, et nous voulons le construire avec les personnes qui travaillent avec ces enfants chaque jour.",
    items: [
      { title: "Orthophonistes", text: "Relisez avec nous les mots, les images et les histoires. L’espace pour suivre plusieurs enfants n’est pas encore prêt." },
      { title: "Centres et associations", text: "Essayez Fahm avec quelques familles et dites-nous ce qui marche et ce qui ne marche pas." },
      { title: "Financeurs", text: "Aidez-nous à le garder gratuit pour les familles et à l’évaluer sérieusement." },
    ],
    contact: "Nous écrire",
    soon: "Adresse de contact bientôt disponible",
  },
  team: { title: "Qui est derrière Fahm", text: "Une équipe de six personnes. Fahm est né en décembre 2026, dans un hackathon sur l’IA et l’inclusion." },
  end: { title: "Le premier mot peut être pour aujourd’hui", text: "Pas besoin de compte pour essayer." },
  foot: "Fahm aide à communiquer. Ce n’est ni un diagnostic ni un traitement.",
};

const en: Copy = {
  meta: { title: "Fahm, a voice for every child", text: "A talking board in Tunisian Derja for children who speak little or not at all." },
  nav: {
    languages: "Language",
    skip: "Skip to content",
    start: "Start",
    links: [
      ["#board", "Try it"],
      ["#inside", "Inside the app"],
      ["#privacy", "Your data"],
      ["#questions", "Questions"],
      ["#partners", "Professionals"],
    ],
  },
  hero: {
    title: "A voice for every child, in our own Derja",
    text: "They tap a picture, and the phone speaks for them.",
    watch: "Watch the demo",
    tryBoard: "Try the board",
    start: "Start",
    resume: "Carry on",
    note: "No account. 5 minutes is enough. The app is in Derja.",
    hear: "Hear the sentence",
  },
  demo: {
    title: "Tap a picture and listen",
    text: "This is the board your child uses. Build a sentence, then tap the green button to hear all of it.",
    video: "Fahm demo video",
    sentence: "The sentence",
    empty: "The sentence appears here",
    speak: "Say the sentence",
    erase: "Delete",
    pages: "Word pages",
  },
  who: {
    title: "They understand more than they can say",
    text: "Many children know what they want, but the word won’t come out. Fahm gives them a way to say it, in the language they hear at home.",
    forTitle: "Fahm is for children who",
    for: ["are about 3 to 12 years old", "speak little or not at all", "recognise pictures and can touch the screen"],
    not: "It can help children with autism, Down syndrome, cerebral palsy or a severe speech difficulty. Fahm does not replace a speech therapist.",
  },
  does: {
    title: "What your child finds inside",
    items: {
      talk: { title: "Talk", text: "158 words in pictures. Each word always keeps its place, so the hand can learn it." },
      day: { title: "My day", text: "Morning and evening steps: what is now, and what comes next." },
      play: { title: "Play", text: "Find the right picture. After two misses the answer shows itself. Nobody ever loses." },
      stories: { title: "My stories", text: "Short stories about the doctor, the classroom and brushing teeth, read aloud." },
      photos: { title: "My photos", text: "Take a photo of the kitchen or the bedroom, and put words on the objects." },
    },
  },
  show: {
    title: "Show me the cup",
    text: "Your child shows an object to the camera, and the phone recognises it and says its name. It knows 8 objects so far: cup, teddy bear, ball, apple, banana, orange, sandwich and pizza.",
    note: "The camera stays off until you turn it on. Pictures are not saved and never leave the phone.",
  },
  start: {
    title: "How to start",
    steps: [
      { title: "Tell us about your child", text: "How they speak, how they touch the screen and what they love. Fahm suggests a board that fits." },
      { title: "Keep the board close", text: "At the table, during play, in the car. Tap the words yourself when you talk to them, too." },
      { title: "See what they said", text: "Every week: the words they used and their longest sentence. You can show it to their speech therapist." },
    ],
  },
  ai: {
    title: "The AI prepares, you decide",
    text: "Write one goal in your own words. Fahm prepares a story, words and exercises for your child.",
    goal: "Ask for water with words",
    steps: [
      { title: "You write the goal", text: "One sentence is enough." },
      { title: "Fahm prepares", text: "A minute or two. Fixed rules check the result before you see it." },
      { title: "You read and decide", text: "Accept it, change it or refuse it." },
      { title: "Your child gets it", text: "Only after you say yes." },
    ],
    approve: "Yes, add it",
    change: "Change something",
    limits: "AI can make mistakes, so read everything before you accept. Goals need an account and internet.",
  },
  privacy: {
    title: "Your data",
    phone: { title: "Stays on the phone", text: "Health answers, allergies, photos and the PIN." },
    server: { title: "Goes to the server, only with an account", text: "First name, birth year, boy or girl, speech level and number of pictures, the words tapped and the goals you write. The AI reads the goal, so leave out names and health details." },
    never: { title: "What we don’t do", text: "We don’t record your child’s voice, and we don’t try to read feelings from their face." },
  },
  research: {
    title: "What research says",
    items: [
      { text: "In 27 cases that were followed closely, nobody lost speech after starting another way to communicate. 89% gained some, usually a modest amount.", ...STUDIES.millar },
      { text: "For autistic children, these tools do not hold speech back. Gains happen, but they are small and differ from child to child.", ...STUDIES.schlosser },
      { text: "Picture schedules are an evidence-based practice in autism, especially together with structured teaching.", ...STUDIES.knight },
    ],
    note: "These studies looked at tools of this kind, not at Fahm. Fahm has not been tested in a clinical study yet.",
  },
  faq: {
    title: "Questions parents ask",
    items: [
      ["Will the board stop my child from speaking?", "No. Studies have not found that these boards hold speech back. Let your child use both."],
      ["Does it work without internet?", "Yes, once you have opened it online and answered the first questions. Goals and new words need a connection."],
      ["Which phone do I need?", "A phone or a tablet, in the browser. You can add it to the home screen like any app."],
      ["How much does it cost?", "It is free. There is nothing to pay for in the app."],
      ["Whose voice is it?", "A Tunisian woman’s voice, made by computer."],
      ["My child presses everything. Is that normal?", "Very normal. They are finding out what each picture does. Answer as if they meant it."],
      ["Does Fahm replace the speech therapist?", "No, it helps at home. For any health question, ask a doctor or a speech therapist."],
    ],
  },
  partners: {
    title: "Therapists, centres and partners",
    text: "Fahm is just starting, and we want to build it with the people who work with these children every day.",
    items: [
      { title: "Speech therapists", text: "Review the words, pictures and stories with us. The space for following several children is not ready yet." },
      { title: "Centres and associations", text: "Try Fahm with a few families, and tell us what works and what doesn’t." },
      { title: "Funders", text: "Help us keep it free for families and test it properly." },
    ],
    contact: "Contact us",
    soon: "Contact address coming soon",
  },
  team: { title: "Who is behind Fahm", text: "A team of six. Fahm began in December 2026, at a hackathon on AI and inclusion." },
  end: { title: "The first word could be today", text: "You don’t need an account to try it." },
  foot: "Fahm helps with communication. It is not a diagnosis or a treatment.",
};

export const COPY: Record<Lang, Copy> = { ar, fr, en };

/** Pages of the board on the landing page. The words keep the places they have in the app. */
export const BOARD = [
  { id: "core", icon: "hello", label: { ar: "أساسي", fr: "Essentiel", en: "Basics" }, words: ["want", "dont-want", "help", "yes", "no", "sleep", "eat", "drink", "play", "toilet", "hurt", "stop"] },
  { id: "food", icon: "bread", label: { ar: "ماكلة", fr: "Manger", en: "Food" }, words: ["water", "bread", "milk", "juice", "apple", "banana", "couscous", "pasta", "yogurt", "cheese", "egg", "strawberry"] },
  { id: "me", icon: "happy", label: { ar: "حالتي", fr: "Je me sens", en: "I feel" }, words: ["happy", "sad", "angry", "scared", "tired", "upset", "pain", "headache", "toothache", "sick", "hot", "cold"] },
] as const;

/** What the Derja words mean, [French, English]. */
export const MEANING: Record<string, [string, string]> = {
  want: ["je veux", "I want"],
  "dont-want": ["je ne veux pas", "I don’t want"],
  help: ["aide-moi", "help me"],
  yes: ["oui", "yes"],
  no: ["non", "no"],
  sleep: ["dormir", "sleep"],
  eat: ["manger", "eat"],
  drink: ["boire", "drink"],
  play: ["jouer", "play"],
  toilet: ["toilettes", "toilet"],
  hurt: ["j’ai mal", "it hurts"],
  stop: ["ça suffit", "stop"],
  water: ["eau", "water"],
  bread: ["pain", "bread"],
  milk: ["lait", "milk"],
  juice: ["jus", "juice"],
  apple: ["pomme", "apple"],
  banana: ["banane", "banana"],
  couscous: ["couscous", "couscous"],
  pasta: ["pâtes", "pasta"],
  yogurt: ["yaourt", "yogurt"],
  cheese: ["fromage", "cheese"],
  egg: ["œuf", "egg"],
  strawberry: ["fraise", "strawberry"],
  happy: ["content", "happy"],
  sad: ["triste", "sad"],
  angry: ["en colère", "angry"],
  scared: ["j’ai peur", "scared"],
  tired: ["fatigué", "tired"],
  upset: ["contrarié", "upset"],
  pain: ["mal au ventre", "tummy ache"],
  headache: ["mal à la tête", "headache"],
  toothache: ["mal aux dents", "toothache"],
  sick: ["malade", "sick"],
  hot: ["chaud", "hot"],
  cold: ["froid", "cold"],
};
export const meaning = (id: string, lang: Lang) => (lang === "ar" ? null : (MEANING[id]?.[lang === "fr" ? 0 : 1] ?? null));
