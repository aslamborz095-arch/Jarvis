"""Playlists prêtes, par ambiance : une page de titres à ouvrir dans Spotify en un clic. Calculé, sans IA (31/12).
Avant, « fais-moi une playlist » ouvrait une simple recherche et annonçait que la musique était lancée."""
import html, re, threading, urllib.parse

# clé : (titre, mots, conseil, teinte, titres)
AMB = {
    "fete": ("Playlist de fête", r"fetes?|reveillon|nouvel an|soiree|danser|anniversaire|31 decembre|31", "Montez le son après le quatrième titre.", "#ffc861", (
        "September|Earth, Wind & Fire", "Lady (Hear Me Tonight)|Modjo", "Music Sounds Better With You|Stardust", "Uptown Funk|Mark Ronson, Bruno Mars", "Djadja|Aya Nakamura", "One More Time|Daft Punk", "Blinding Lights|The Weeknd",
        "Dancing Queen|ABBA", "Don't Stop 'Til You Get Enough|Michael Jackson", "Alexandrie Alexandra|Claude François", "Levels|Avicii", "I Gotta Feeling|The Black Eyed Peas")),
    "sport": ("Playlist d'entraînement", r"sports?|muscu\w*|entrainements?|seances?|lutte|boxe|mma|courir|course|footing|motivation|motivante?|salle", "Les deux derniers titres pour la dernière série.", "#ff7a59", (
        "Remember the Name|Fort Minor", "Seven Nation Army|The White Stripes", "Stronger|Kanye West", "Can't Hold Us|Macklemore & Ryan Lewis", "DNA.|Kendrick Lamar", "Eye of the Tiger|Survivor", "Killing in the Name|Rage Against the Machine",
        "Numb / Encore|Jay-Z, Linkin Park", "Thunderstruck|AC/DC", "Power|Kanye West", "Lose Yourself|Eminem", "Till I Collapse|Eminem")),
    "calme": ("Playlist pour dormir", r"calmes?|dormir|sommeil|detente|relax\w*|repos|apaisante?|douce|zen|meditation", "Volume bas, écran éteint, arrêt au bout de quarante minutes.", "#9fc0ff", (
        "Comptine d'un autre été|Yann Tiersen", "Gymnopédie No. 1|Erik Satie", "Nuvole Bianche|Ludovico Einaudi", "River Flows in You|Yiruma", "Near Light|Ólafur Arnalds", "Clair de lune|Claude Debussy", "Nocturne op. 9 no 2|Frédéric Chopin",
        "Experience|Ludovico Einaudi", "Says|Nils Frahm", "Spiegel im Spiegel|Arvo Pärt", "An Ending (Ascent)|Brian Eno", "Weightless|Marconi Union")),
    "travail": ("Playlist de concentration", r"travail\w*|concentr\w*|etudier|reviser|revisions?|ecrire|ecriture|lire|coder", "Presque pas de paroles : l'attention reste sur la tâche.", "#7fe3c4", (
        "Awake|Tycho", "Cirrus|Bonobo", "A Walk|Tycho", "Open Eye Signal|Jon Hopkins", "Kiara|Bonobo", "Avril 14th|Aphex Twin", "Cornfield Chase|Hans Zimmer", "Emerald Rush|Jon Hopkins", "Arrival of the Birds|The Cinematic Orchestra", "Strobe|deadmau5", "Time|Hans Zimmer", "Opus|Eric Prydz")),
    "route": ("Playlist de route", r"route|moto|voiture|conduire|rouler|balade|trajet|voyage|road trip", "À moto : par l'intercom du casque, volume bas. Les écouteurs sont interdits en conduisant.", "#ff9d4d", (
        "Take It Easy|Eagles", "Go Your Own Way|Fleetwood Mac", "Sultans of Swing|Dire Straits", "Runnin' Down a Dream|Tom Petty", "Born to Be Wild|Steppenwolf", "Radar Love|Golden Earring", "Are You Gonna Go My Way|Lenny Kravitz",
        "Everlong|Foo Fighters", "Life Is a Highway|Tom Cochrane", "Highway to Hell|AC/DC", "Paradise City|Guns N' Roses", "Free Bird|Lynyrd Skynyrd")),
    "amour": ("Playlist pour deux", r"amour\w*|romantiques?|couple|copine|copain|a deux|en amoureux|diner|saint[ -]valentin", "Assez bas pour parler par-dessus.", "#ff8fb0", (
        "At Last|Etta James", "Let's Stay Together|Al Green", "Best Part|Daniel Caesar, H.E.R.", "La Vie en rose|Édith Piaf", "Your Song|Elton John", "Je l'aime à mourir|Francis Cabrel", "All of Me|John Legend",
        "Make You Feel My Love|Adele", "Thinking Out Loud|Ed Sheeran", "Perfect|Ed Sheeran", "Die With A Smile|Lady Gaga, Bruno Mars", "Can't Help Falling in Love|Elvis Presley")),
    "rap": ("Playlist rap français", r"rap|hip[ -]hop", "Du plus ancien au plus récent, ou presque.", "#c9a7ff", (
        "Ma Benz|Suprême NTM", "Demain c'est loin|IAM", "Petit frère|IAM", "92i Veyron|Booba", "Sapés comme jamais|Gims, Niska", "DA|PNL", "Macarena|Damso", "Réseaux|Niska", "Basique|Orelsan", "Au DD|PNL", "Bande organisée|13 Organisé", "La quête|Orelsan")),
    "nuit": ("Playlist de nuit", r"nuits?|garde|veille|tard|insomnie", "Assez douce pour la ronde, assez vivante pour rester éveillé.", "#8fd0ff", (
        "Nightcall|Kavinsky", "Porcelain|Moby", "Intro|The xx", "Teardrop|Massive Attack", "Midnight City|M83", "La femme d'argent|Air", "Instant Crush|Daft Punk, Julian Casablancas", "Glory Box|Portishead", "Redbone|Childish Gambino", "Breathe|Télépopmusik", "Resonance|HOME", "After Dark|Mr.Kitty")),
}


def choix(q):
    from toolbox import plain
    q = plain(q or "")
    return next((k for k, v in AMB.items() if re.search(rf"\b(?:{v[1]})\b", q)), "")      # l'ordre compte : « la nuit du réveillon » est une fête


def page(k):
    t, _, conseil, c, L = AMB[k]
    e = html.escape
    li = "".join(f'<li style="--i:{i}"><a href="https://open.spotify.com/search/{urllib.parse.quote(x.replace("|", " "), safe="")}" target="_blank" rel="noopener"><b>{e(x.split("|")[0])}</b><span>{e(x.split("|")[1])}</span><i>Écouter</i></a></li>' for i, x in enumerate(L))
    barres = "".join(f'<i style="--h:{h};--d:{d}s"></i>' for h, d in ((.5, 1.1), (.9, .8), (.65, 1.3), (1, .95), (.4, 1.2), (.8, .85), (.55, 1.05)))
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(t)}</title><style>
body{{padding:30px 20px 70px}}main{{max-width:760px;width:100%;margin:0 auto}}header{{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;margin-bottom:8px}}h1{{font-size:clamp(30px,7vw,48px);font-weight:400;line-height:1.05}}
.eq{{display:flex;align-items:flex-end;gap:5px;height:52px;flex:none}}.eq i{{width:6px;height:calc(var(--h)*100%);border-radius:3px;background:{c};transform-origin:bottom;animation:eq var(--d) ease-in-out infinite alternate}}@keyframes eq{{to{{transform:scaleY(.3)}}}}
p{{color:var(--doux);line-height:1.5}}ol{{list-style:none;padding:0;margin:22px 0;counter-reset:n}}li{{counter-increment:n}}li a{{display:grid;grid-template-columns:34px minmax(0,1fr) auto;gap:0 12px;align-items:center;padding:11px 10px;border-radius:10px;color:inherit;text-decoration:none}}li+li a{{box-shadow:0 -1px 0 color-mix(in srgb,var(--doux) 18%,transparent)}}
li a::before{{content:counter(n);grid-row:1/3;color:{c};font-variant-numeric:tabular-nums}}li b{{font-weight:500;font-size:18px}}li span{{grid-column:2;color:var(--doux);font-size:15px}}li i{{grid-column:3;grid-row:1/3;font-style:normal;font-size:14px;color:{c}}}li a:hover,li a:focus-visible{{background:color-mix(in srgb,{c} 13%,transparent)}}
@media(prefers-reduced-motion:reduce){{.eq i{{animation:none}}}}</style></head><body data-theme="nuit"><main><header><h1>{e(t)}</h1><div class="eq" aria-hidden="true">{barres}</div></header><p>{e(conseil)}</p><ol>{li}</ol><button id="c">Copier la liste</button><p style="margin-top:14px">Un titre s'ouvre dans la recherche Spotify : il reste à appuyer sur lecture.</p></main><script>
document.getElementById("c").onclick=async e=>{{const t=[...document.querySelectorAll("li")].map(l=>l.querySelector("b").textContent+" – "+l.querySelector("span").textContent).join("\\n");try{{await navigator.clipboard.writeText(t);e.target.textContent="Liste copiée"}}catch{{e.target.textContent="Copie refusée par le navigateur"}}}}</script></body></html>"""


def playlist_page(mood: str = ""):
    import studio
    k = mood if mood in AMB else choix(mood) or "fete"
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{AMB[k][0]}.html"
    p.write_text(studio.avec_kit(page(k)), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    L = [x.split("|") for x in AMB[k][4]]
    return f"Page créée : {p}\n{AMB[k][0]}, {len(L)} titres :\n" + "\n".join(f"{i}. {a}, {b}" for i, (a, b) in enumerate(L, 1)) + "\nRien n'est lancé : touchez un titre, il s'ouvre dans Spotify."


def dit(m):
    import brain
    k = choix(m.string)
    if not k:
        return "Pour quelle ambiance, monsieur ? Fête, sport, nuit, sommeil, concentration, route, à deux, ou rap français."
    r = playlist_page(k)
    brain._cartes("playlist_page", r)
    return r.split("\n", 1)[1]


SPECS = [("playlist_page", "Crée une playlist prête (douze titres) à ouvrir dans Spotify : fete, sport, nuit, calme, travail, route, amour, rap.", {"type": "object", "properties": {"mood": {"type": "string", "enum": list(AMB)}}, "required": ["mood"]})]
FUNCS = {"playlist_page": playlist_page}
DANGEROUS = set()
