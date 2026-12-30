"""Phrases utiles à l'accueil et à la sûreté d'un hôpital, en cinq langues : à montrer en grand à la personne, à écouter, à réviser. Sans IA (30/12).
Traductions écrites à la main, vouvoiement partout ; arabe standard, compris du plus grand nombre."""
import json, re

NOM = "Phrases-utiles.html"
LANGUES = {"en": "Anglais", "de": "Allemand", "it": "Italien", "es": "Espagnol", "ar": "Arabe"}
P = {"Accueil": [
    ("Bonjour, je travaille à la sécurité de l'hôpital.", "Hello, I work in hospital security.", "Guten Tag, ich arbeite beim Sicherheitsdienst des Krankenhauses.", "Buongiorno, lavoro nella sicurezza dell'ospedale.", "Hola, trabajo en la seguridad del hospital.", "مرحباً، أعمل في أمن المستشفى."),
    ("Parlez-vous français ou anglais ?", "Do you speak French or English?", "Sprechen Sie Französisch oder Englisch?", "Parla francese o inglese?", "¿Habla francés o inglés?", "هل تتكلم الفرنسية أو الإنجليزية؟"),
    ("L'accueil est par ici, suivez-moi.", "Reception is this way, please follow me.", "Die Anmeldung ist hier entlang, folgen Sie mir bitte.", "L'accettazione è da questa parte, mi segua.", "La recepción está por aquí, sígame.", "الاستقبال من هنا، اتبعني من فضلك."),
    ("Asseyez-vous ici, on va vous appeler.", "Please sit here, you will be called.", "Setzen Sie sich bitte hierhin, Sie werden aufgerufen.", "Si sieda qui, la chiameranno.", "Siéntese aquí, le van a llamar.", "اجلس هنا من فضلك، سينادونك."),
    ("L'attente peut être longue.", "The wait may be long.", "Die Wartezeit kann lang sein.", "L'attesa può essere lunga.", "La espera puede ser larga.", "قد يكون الانتظار طويلاً."),
    ("Les cas les plus graves passent d'abord.", "The most serious cases go first.", "Die schwersten Fälle kommen zuerst dran.", "I casi più gravi passano per primi.", "Los casos más graves pasan primero.", "الحالات الأخطر تمر أولاً.")],
  "Urgence": [
    ("Où avez-vous mal ?", "Where does it hurt?", "Wo haben Sie Schmerzen?", "Dove le fa male?", "¿Dónde le duele?", "أين تشعر بالألم؟"),
    ("Depuis quand ?", "Since when?", "Seit wann?", "Da quando?", "¿Desde cuándo?", "منذ متى؟"),
    ("Avez-vous une allergie ?", "Do you have any allergies?", "Haben Sie eine Allergie?", "Ha allergie?", "¿Tiene alguna alergia?", "هل لديك حساسية؟"),
    ("Prenez-vous des médicaments ?", "Are you taking any medicine?", "Nehmen Sie Medikamente?", "Prende dei farmaci?", "¿Toma algún medicamento?", "هل تتناول أدوية؟"),
    ("Êtes-vous enceinte ?", "Are you pregnant?", "Sind Sie schwanger?", "È incinta?", "¿Está embarazada?", "هل أنتِ حامل؟"),
    ("J'appelle un soignant tout de suite.", "I'm calling a nurse right now.", "Ich rufe sofort eine Pflegekraft.", "Chiamo subito un infermiere.", "Llamo a un enfermero ahora mismo.", "سأنادي الممرض حالاً.")],
  "Calmer": [
    ("Je comprends, je vais vous aider.", "I understand, I will help you.", "Ich verstehe, ich helfe Ihnen.", "Capisco, la aiuto.", "Lo entiendo, voy a ayudarle.", "أفهمك، سأساعدك."),
    ("Parlez calmement, s'il vous plaît.", "Please speak calmly.", "Bitte sprechen Sie ruhig.", "Parli con calma, per favore.", "Hable con calma, por favor.", "تكلم بهدوء من فضلك."),
    ("Restez ici avec moi.", "Stay here with me.", "Bleiben Sie hier bei mir.", "Resti qui con me.", "Quédese aquí conmigo.", "ابقَ هنا معي."),
    ("Voulez-vous appeler quelqu'un ?", "Would you like to call someone?", "Möchten Sie jemanden anrufen?", "Vuole chiamare qualcuno?", "¿Quiere llamar a alguien?", "هل تريد الاتصال بأحد؟")],
  "Sûreté": [
    ("Cette zone est interdite au public.", "This area is closed to the public.", "Dieser Bereich ist für Besucher gesperrt.", "Quest'area è vietata al pubblico.", "Esta zona está prohibida al público.", "هذه المنطقة ممنوعة على الزوار."),
    ("Il est interdit de fumer ici.", "Smoking is not allowed here.", "Hier ist Rauchen verboten.", "Qui è vietato fumare.", "Aquí está prohibido fumar.", "التدخين ممنوع هنا."),
    ("Il est interdit de filmer ici.", "Filming is not allowed here.", "Hier darf nicht gefilmt werden.", "Qui è vietato filmare.", "Aquí está prohibido grabar.", "التصوير ممنوع هنا."),
    ("Ouvrez votre sac, s'il vous plaît.", "Please open your bag.", "Öffnen Sie bitte Ihre Tasche.", "Apra la borsa, per favore.", "Abra su bolso, por favor.", "افتح حقيبتك من فضلك."),
    ("Un seul visiteur à la fois.", "One visitor at a time.", "Nur ein Besucher auf einmal.", "Un visitatore alla volta.", "Un solo visitante a la vez.", "زائر واحد فقط في كل مرة."),
    ("Calmez-vous, sinon je devrai appeler la police.", "Please calm down, or I will have to call the police.", "Beruhigen Sie sich bitte, sonst muss ich die Polizei rufen.", "Si calmi, altrimenti dovrò chiamare la polizia.", "Cálmese, por favor, o tendré que llamar a la policía.", "اهدأ من فضلك، وإلا سأتصل بالشرطة."),
    ("Évacuez, la sortie est par ici.", "Please evacuate, the exit is this way.", "Bitte verlassen Sie das Gebäude, der Ausgang ist hier entlang.", "Evacuate, l'uscita è da questa parte.", "Evacúen, la salida es por aquí.", "أخلوا المكان، المخرج من هنا.")]}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Phrases utiles</title><style>
body{padding:22px 20px 60px}main{max-width:820px}h1{font-size:clamp(23px,4vw,29px);margin-bottom:12px}.L{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}.L button{min-height:44px;padding:0 16px}.L .actif{background:var(--accent);color:#04121a;border-color:transparent}
h2{font-size:16px;font-weight:600;color:var(--doux);margin:24px 0 2px}.p{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 14px;align-items:center;width:100%;text-align:left;background:none;border:0;border-top:1px solid var(--trait);border-radius:0;padding:13px 0;min-height:0;font:inherit;color:inherit;cursor:pointer}.p b{font-weight:600;font-size:18px;line-height:1.35}.p small{color:var(--doux);font-size:15px;grid-row:2}.p span{grid-row:1/3;grid-column:2;color:var(--accent);font-size:14px}.p:hover b{color:var(--accent)}.cache b{filter:blur(7px);transition:filter .2s}.cache.vu b{filter:none}
dialog.gd{border:0;padding:0;width:100vw;height:100dvh;max-width:none;max-height:none;background:#f7fbfd;color:#06131b}dialog.gd[open]{display:grid;grid-template-rows:1fr auto;animation:ou .3s cubic-bezier(.2,.8,.2,1)}@keyframes ou{from{opacity:0;transform:scale(.96)}}.gd .t{display:grid;place-content:center;padding:6vw;text-align:center;font:600 clamp(38px,9.5vw,104px)/1.16 var(--titre);text-wrap:balance}.gd .b{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;padding:16px 20px calc(16px + env(safe-area-inset-bottom));border-top:1px solid #d5e2e9;font-size:16px;color:#40565f}.gd button{min-height:50px;padding:0 20px;background:#fff;color:#06131b;border:1px solid #b9cbd4}.gd .o{background:#0a6f95;color:#fff;border-color:transparent}.note{color:var(--doux);font-size:14px;margin-top:22px;max-width:66ch}@media(prefers-reduced-motion:reduce){dialog.gd[open]{animation:none}}
</style></head><body data-theme="nuit"><main><h1>Phrases utiles</h1><div class="L" id="g" role="group" aria-label="Langue"></div><div class="L"><button id="r" aria-pressed="false">Réviser</button></div><div id="l"></div><p class="note">Touchez une phrase : elle s'affiche en grand, tournez l'écran vers la personne. Pour un échange médical, un interprète ou un soignant qui parle la langue reste nécessaire.</p></main><dialog class="gd" id="d"><div class="t" id="t"></div><div class="b"><span id="f"></span><div><button class="o" id="o">Écouter</button> <button id="x">Fermer</button></div></div></dialog><script>
const P=__P__,L=__L__,K=Object.keys(L),$=Kit.$,el=Kit.el,e=Kit.esc,d=Kit.memo("langues",{});if(__X__)d.v.l=__X__;if(!L[d.v.l])d.v.l=K[0];let rev=false,cur=null;const S=window.speechSynthesis,voix=l=>S?S.getVoices().find(v=>v.lang.toLowerCase().startsWith(l)):null;
function dessine(){const l=d.v.l,i=K.indexOf(l)+1;$("#g").replaceChildren(...K.map(k=>{const b=el(`<button class="${k===l?"actif":""}" aria-pressed="${k===l}">${L[k]}</button>`);b.onclick=()=>{d.v.l=k;d.garder();dessine()};return b}));$("#r").classList.toggle("actif",rev);$("#r").setAttribute("aria-pressed",rev);
 $("#l").replaceChildren(...Object.entries(P).flatMap(([n,X])=>[el(`<h2>${e(n)}</h2>`),...X.map(x=>{const b=el(`<button class="p ${rev?"cache":""}"><b lang="${l}" ${l==="ar"?'dir="rtl" style="text-align:left"':""}>${e(x[i])}</b><small>${e(x[0])}</small><span>${rev?"Vérifier":"Montrer"}</span></button>`);b.onclick=()=>{if(rev&&!b.classList.contains("vu")){b.classList.add("vu");b.lastChild.textContent="Montrer";return dis(x[i],l)}montre(x[i],x[0],l)};return b})]))}
function dis(t,l){const v=voix(l);if(!v)return;S.cancel();const u=new SpeechSynthesisUtterance(t);u.voice=v;u.lang=v.lang;u.rate=.88;S.speak(u)}
function montre(t,f,l){cur=[t,l];const T=$("#t");T.textContent=t;T.lang=l;T.dir=l==="ar"?"rtl":"ltr";$("#f").textContent=f;$("#o").hidden=!voix(l);$("#d").showModal();$("#x").focus()}
$("#o").onclick=()=>dis(...cur);$("#x").onclick=()=>{S?.cancel();$("#d").close()};$("#r").onclick=()=>{rev=!rev;dessine()};S?.addEventListener?.("voiceschanged",()=>{if(cur)$("#o").hidden=!voix(cur[1])});dessine();
</script></body></html>"""


def phrases_show(language: str = ""):
    """Ouvre les phrases utiles dans une langue."""
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p, j = studio.APPS / NOM, lambda x: json.dumps(x, ensure_ascii=False)
    p.write_text(studio.avec_kit(PAGE.replace("__P__", j(P)).replace("__L__", j(LANGUES)).replace("__X__", j(language if language in LANGUES else ""))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[langues] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q):
    import brain
    from toolbox import plain
    k = next((c for c, n in LANGUES.items() if plain(n) in q), "en")
    brain._cartes("phrases_show", phrases_show(k))
    i = list(LANGUES).index(k) + 1
    L = [P["Accueil"][0], P["Accueil"][3], P["Urgence"][0], P["Urgence"][5], P["Calmer"][0], P["Sûreté"][0]]
    return f"Phrases utiles en {LANGUES[k].lower()} :\n" + "\n".join(f"- {x[0]} {x[i]}" for x in L) + f"\n{sum(map(len, P.values()))} phrases sont à l'écran, en cinq langues : touchez-en une pour la montrer en grand."


SPECS = [("phrases_show", "Ouvre les phrases utiles à l'hôpital (accueil, urgence, calmer, sûreté) en anglais, allemand, italien, espagnol ou arabe, à montrer en grand ou à réviser.",
          {"type": "object", "properties": {"language": {"type": "string", "enum": list(LANGUES)}}, "required": []})]
FUNCS = {"phrases_show": phrases_show}
DANGEROUS = set()
