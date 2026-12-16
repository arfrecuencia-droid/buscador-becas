"""
Servidor local del buscador de becas.
- Sirve index.html (la app).
- /api/buscar?q=texto  -> consulta en vivo las fuentes configuradas y devuelve links que parecen convocatorias.

Solo biblioteca estándar de Python (sin instalar nada).
Uso:  python server.py            (escucha en 0.0.0.0:8080, accesible desde la red local)
"""
import json
import os
import re
import socket
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PUERTO = int(os.environ.get("PUERTO", "8080"))
TIMEOUT = 12
CACHE_SEGUNDOS = 15 * 60
USER_AGENT = "BuscadorBecas/1.0 (uso personal, consulta puntual)"

# Fuentes en vivo. Solo páginas de listado de convocatorias.
# Las que no tienen URL confiable quedan fuera hasta verificarlas.
FUENTES = [
    {"nombre": "INAMU", "grupo": "Argentina", "url": "https://www.inamu.gob.ar"},
    {"nombre": "Fondo Nacional de las Artes", "grupo": "Argentina", "url": "https://fnartes.gob.ar"},
    {"nombre": "Secretaría de Cultura de la Nación", "grupo": "Argentina", "url": "https://www.argentina.gob.ar/cultura/convocatorias"},
    {"nombre": "Gobierno de Río Negro", "grupo": "Argentina", "url": "https://www.rionegro.gov.ar"},
    {"nombre": "Recursos Culturales", "grupo": "Argentina", "url": "https://recursosculturales.com"},
    {"nombre": "Ibermúsicas", "grupo": "Iberoamérica", "url": "https://www.ibermusicas.org"},
    {"nombre": "OEI", "grupo": "Iberoamérica", "url": "https://oei.int"},
    {"nombre": "On the Move", "grupo": "Internacional", "url": "https://on-the-move.org/news/deadlines"},
    {"nombre": "Res Artis", "grupo": "Internacional", "url": "https://resartis.org/open-calls"},
    {"nombre": "Reviewed by Artists", "grupo": "Internacional", "url": "https://reviewedbyartists.com/open-calls"},
    {"nombre": "Artificial Nouveau", "grupo": "Internacional", "url": "https://artificialnouveau.com"},
    # Nacionales ampliadas
    {"nombre": "Teatro Nacional (INT)", "grupo": "Argentina", "url": "https://www.inteatro.gob.ar/convocatorias"},
    {"nombre": "INCAA", "grupo": "Argentina", "url": "https://www.incaa.gob.ar/convocatorias"},
    {"nombre": "MICA (industrias culturales)", "grupo": "Argentina", "url": "https://mica.gob.ar/convocatorias"},
    {"nombre": "Secretaría de Cultura de la Nación – todas las convocatorias", "grupo": "Argentina", "url": "https://www.cultura.gob.ar/convocatorias"},
    {"nombre": "Cultura de Chubut", "grupo": "Argentina", "url": "https://www.cultura.chubut.gov.ar/convocatorias"},
    # Internacionales (directorios verificados)
    {"nombre": "On the Move – Música y sonido", "grupo": "Internacional", "url": "https://on-the-move.org/disciplines/music-sound"},
    {"nombre": "On the Move – Artes escénicas", "grupo": "Internacional", "url": "https://on-the-move.org/disciplines/performing-arts"},
    {"nombre": "On the Move – Artes visuales y diseño", "grupo": "Internacional", "url": "https://on-the-move.org/disciplines/visual-arts-design"},
    {"nombre": "On the Move – Literatura", "grupo": "Internacional", "url": "https://on-the-move.org/disciplines/literature"},
    {"nombre": "Artist Communities – directorio de residencias", "grupo": "Internacional", "url": "https://artistcommunities.org/residencies/directory"},
    {"nombre": "Artrabbit – oportunidades para artistas", "grupo": "Internacional", "url": "https://www.artrabbit.com/artist-opportunities"},
    {"nombre": "Hyperallergic – oportunidades", "grupo": "Internacional", "url": "https://hyperallergic.com/category/opportunities"},
    {"nombre": "e-flux – anuncios de convocatorias", "grupo": "Internacional", "url": "https://www.e-flux.com/announcements/"},
    {"nombre": "European Theatre Convention – convocatorias", "grupo": "Internacional", "url": "https://europeantheatre.eu/open-calls-grants"},
    {"nombre": "NYWIFT – convocatorias de cine", "grupo": "Internacional", "url": "https://www.nywift.org/calls-for-submissions/"},
    {"nombre": "Villa Albertine – convocatorias", "grupo": "Internacional", "url": "https://villa-albertine.org/va/professionals/call-for-applications-albertine-music-2026/"},
    # Etapa 2: Iberoamérica y otros países (páginas de listado verificadas)
    {"nombre": "Iberescena – convocatorias (teatro, danza, circo)", "grupo": "Iberoamérica", "url": "https://www.iberescena.org/convocatorias"},
    {"nombre": "Fondos de Cultura (Chile)", "grupo": "Iberoamérica", "url": "https://www.fondosdecultura.cl"},
    {"nombre": "Ministerio de las Culturas (Chile) – convocatorias", "grupo": "Iberoamérica", "url": "https://www.cultura.gob.cl/convocatorias"},
    {"nombre": "Universidad de Chile – convocatorias", "grupo": "Iberoamérica", "url": "https://uchile.cl/convocatorias"},
    {"nombre": "Ministerio de Educación y Cultura (Uruguay) – convocatorias", "grupo": "Iberoamérica", "url": "https://www.gub.uy/ministerio-educacion-cultura/comunicacion/convocatorias"},
    {"nombre": "Ministerio de Cultura de Colombia – convocatorias", "grupo": "Iberoamérica", "url": "https://www.mincultura.gov.co/convocatorias"},
    {"nombre": "IMCINE (cine, México)", "grupo": "Iberoamérica", "url": "https://www.imcine.gob.mx"},
    {"nombre": "Ministerio de Cultura de España – artes escénicas", "grupo": "Iberoamérica", "url": "https://www.cultura.gob.es/cultura/areas/artesescenicas.html"},
    {"nombre": "Cultura de Brasil – editais abertos", "grupo": "Iberoamérica", "url": "https://www.gov.br/cultura/pt-br/assuntos/editais/inscricoes-abertas"},
    {"nombre": "Ministerio de Cultura de Francia – convocatorias", "grupo": "Internacional", "url": "https://www.culture.gouv.fr/catalogue-des-demarches-et-subventions/appels-a-projets-candidatures"},
    {"nombre": "Dance Europe – oportunidades de danza", "grupo": "Internacional", "url": "https://www.danceeurope.net"},
    {"nombre": "PEN International – convocatorias de literatura", "grupo": "Internacional", "url": "https://www.pen-international.org"},
    {"nombre": "World Press Photo – concurso de fotografía", "grupo": "Internacional", "url": "https://www.worldpressphoto.org/contest"},
    # Etapa 2 (ronda 2): organismos y directorios verificados
    {"nombre": "Santa Cruz – gobierno provincial", "grupo": "Argentina", "url": "https://www.santacruz.gob.ar"},
    {"nombre": "Ciudad de Buenos Aires – cultura", "grupo": "Argentina", "url": "https://www.buenosaires.gob.ar/cultura"},
    {"nombre": "Idartes (Bogotá, artes)", "grupo": "Iberoamérica", "url": "https://www.idartes.gov.co"},
    {"nombre": "ProImágenes Colombia (audiovisual)", "grupo": "Iberoamérica", "url": "https://www.proimagenescolombia.com"},
    {"nombre": "Ministerio de Cultura de Perú", "grupo": "Iberoamérica", "url": "https://www.gob.pe/cultura"},
    {"nombre": "Ministerio de Cultura de Panamá", "grupo": "Iberoamérica", "url": "https://www.micultura.gob.pa"},
    {"nombre": "Ministerio de Cultura de México – cultura.gob.mx", "grupo": "Iberoamérica", "url": "https://www.cultura.gob.mx"},
    {"nombre": "Cultura de Paraguay", "grupo": "Iberoamérica", "url": "https://www.cultura.gov.py"},
    {"nombre": "FONAM (Uruguay, música)", "grupo": "Iberoamérica", "url": "https://www.fonam.org.uy"},
    {"nombre": "DGArtes (Portugal, artes)", "grupo": "Iberoamérica", "url": "https://www.dgartes.gov.pt"},
    {"nombre": "Fundação Calouste Gulbenkian (Portugal)", "grupo": "Iberoamérica", "url": "https://www.gulbenkian.pt"},
    {"nombre": "Artcena (Francia, artes escénicas)", "grupo": "Internacional", "url": "https://www.artcena.fr"},
    {"nombre": "CNL (Francia, libro y literatura)", "grupo": "Internacional", "url": "https://www.cnl.fr"},
    {"nombre": "CNC (Francia, cine)", "grupo": "Internacional", "url": "https://www.cnc.fr"},
    {"nombre": "Institut français (cooperación cultural)", "grupo": "Internacional", "url": "https://www.institutfrancais.com"},
    {"nombre": "Onda (Francia, audiovisual y danza)", "grupo": "Internacional", "url": "https://www.onda.fr"},
    {"nombre": "BFI (Reino Unido, cine)", "grupo": "Internacional", "url": "https://www.bfi.org.uk"},
    {"nombre": "Creative Scotland", "grupo": "Internacional", "url": "https://www.creativescotland.com"},
    {"nombre": "Mondriaan Fonds (Países Bajos)", "grupo": "Internacional", "url": "https://www.mondriaanfonds.nl"},
    {"nombre": "IETM (teatro y danza en Europa)", "grupo": "Internacional", "url": "https://www.ietm.org/en"},
    {"nombre": "Biennale di Venezia", "grupo": "Internacional", "url": "https://www.labiennale.org"},
    {"nombre": "Kulturstiftung des Bundes (Alemania)", "grupo": "Internacional", "url": "https://www.kulturstiftung-des-bundes.de"},
    {"nombre": "NRW Kultursekretariat (Alemania)", "grupo": "Internacional", "url": "https://www.nrw-kultursekretariat.de"},
    {"nombre": "BKM (Alemania, cultura)", "grupo": "Internacional", "url": "https://www.bkm.de"},
    {"nombre": "Tanzkongress (Alemania, danza)", "grupo": "Internacional", "url": "https://www.tanzkongress.de"},
    {"nombre": "Tanzfonds Erbe (Alemania, danza)", "grupo": "Internacional", "url": "https://www.tanzfonds.de"},
    {"nombre": "Nordisk Kulturfond (países nórdicos)", "grupo": "Internacional", "url": "https://www.nordiskkulturfond.org"},
    {"nombre": "Kunstfond (Noruega)", "grupo": "Internacional", "url": "https://www.kunstfond.no"},
    {"nombre": "Pro Helvetia (Suiza)", "grupo": "Internacional", "url": "https://www.prohelvetia.ch"},
    {"nombre": "Arts Council Ireland", "grupo": "Internacional", "url": "https://www.artscouncil.ie"},
    {"nombre": "Screen Ireland (cine)", "grupo": "Internacional", "url": "https://www.screenireland.ie"},
    {"nombre": "Ministerio de Cultura de Austria (BMKÖS)", "grupo": "Internacional", "url": "https://www.bmkoes.gv.at"},
    {"nombre": "Telefilm Canadá (cine)", "grupo": "Internacional", "url": "https://www.telefilm.ca"},
    {"nombre": "Arts Ontario", "grupo": "Internacional", "url": "https://www.arts.on.ca"},
    {"nombre": "CFMDC (Canadá, cine independiente)", "grupo": "Internacional", "url": "https://www.cfmdc.org"},
    {"nombre": "NFB (Canadá, cine)", "grupo": "Internacional", "url": "https://www.nfb.ca"},
    {"nombre": "Ontario Creates (industrias creativas)", "grupo": "Internacional", "url": "https://www.ontariocreates.ca"},
    {"nombre": "NYFA (Nueva York, artistas)", "grupo": "Internacional", "url": "https://www.nyfa.org"},
    {"nombre": "National Endowment for the Arts (EE.UU.)", "grupo": "Internacional", "url": "https://www.arts.gov"},
    {"nombre": "ArtConnect (directorio de convocatorias)", "grupo": "Internacional", "url": "https://www.artconnect.org"},
    {"nombre": "CallForEntry (convocatorias de arte)", "grupo": "Internacional", "url": "https://www.callforentry.org"},
    {"nombre": "Australia Council for the Arts", "grupo": "Internacional", "url": "https://www.australiacouncil.gov.au/funding"},
    {"nombre": "Japan Foundation (intercambio cultural)", "grupo": "Internacional", "url": "https://www.japanfoundation.org"},
    {"nombre": "Agency for Cultural Affairs (Japón)", "grupo": "Internacional", "url": "https://www.acc.go.jp"},
    {"nombre": "National Arts Council (Singapur)", "grupo": "Internacional", "url": "https://www.nac.gov.sg"},
    {"nombre": "Asian Cultural Council (becas)", "grupo": "Internacional", "url": "https://www.asianculturalcouncil.org"},
    {"nombre": "Cinéfondation (Cannes, guion y cine)", "grupo": "Internacional", "url": "https://www.cinefondation.com"},
    {"nombre": "Berlinale (festival de cine)", "grupo": "Internacional", "url": "https://www.berlinale.de"},
    {"nombre": "Ars Electronica (arte digital)", "grupo": "Internacional", "url": "https://ars.electronica.art"},
    {"nombre": "Transmediale (arte digital, Berlín)", "grupo": "Internacional", "url": "https://www.transmediale.de"},
    {"nombre": "MUTEK (música electrónica y arte digital)", "grupo": "Internacional", "url": "https://www.mutek.org"},
    {"nombre": "ZKM (Karlsruhe, arte y medios)", "grupo": "Internacional", "url": "https://www.zkm.de"},
    {"nombre": "Design Council (Reino Unido, diseño)", "grupo": "Internacional", "url": "https://www.designcouncil.org.uk"},
    {"nombre": "Designtrust (diseño)", "grupo": "Internacional", "url": "https://www.designtrust.org"},
    {"nombre": "Trans Artists (residencias)", "grupo": "Internacional", "url": "https://www.transartists.org"},
    {"nombre": "Opportunity Desk (oportunidades para artistas)", "grupo": "Internacional", "url": "https://www.opportunitydesk.org"},
    {"nombre": "FestHome (festivales y laboratorios de cine)", "grupo": "Internacional", "url": "https://www.festhome.com"},
    {"nombre": "No Film School (becas y laboratorios)", "grupo": "Internacional", "url": "https://www.nofilmschool.com"},
    {"nombre": "Biennial Foundation (bienales)", "grupo": "Internacional", "url": "https://www.biennialfoundation.org"},
    {"nombre": "Music in Africa (convocatorias musicales)", "grupo": "Internacional", "url": "https://www.musicinafrica.net"},
    {"nombre": "MediaDesk (cine y medios)", "grupo": "Internacional", "url": "https://www.mediadesk.org"},
    # Músicas del mundo, instrumental y arte sonoro
    {"nombre": "Sounds Australia (convocatorias musicales)", "grupo": "Internacional", "url": "https://soundsaustralia.com.au"},
    {"nombre": "Wales Arts International – oportunidades", "grupo": "Internacional", "url": "https://wai.org.uk/news-jobs-opportunities"},
    {"nombre": "Sound and Music (Reino Unido) – oportunidades", "grupo": "Internacional", "url": "https://www.soundandmusic.org/opportunities"},
    {"nombre": "American Composers Forum", "grupo": "Internacional", "url": "https://www.composersforum.org"},
    {"nombre": "IAMIC (centros de información musical)", "grupo": "Internacional", "url": "https://www.iamic.net"},
    {"nombre": "Akademie der Künste – residencia de música electroacústica", "grupo": "Internacional", "url": "https://www.adk.de/en/academy/studio-for-electroacoustic-music/residency.htm"},
    {"nombre": "jazzahead! (feria y showcases de jazz, Bremen)", "grupo": "Internacional", "url": "https://www.jazzahead.de"},
    {"nombre": "Bemis Center (residencias de arte sonoro)", "grupo": "Internacional", "url": "https://www.bemiscenter.org/residency"},
]

# Palabras que indican que un link podría ser una convocatoria (ES / EN / PT).
PALABRAS_CONVOCATORIA = [
    "beca", "becas", "convocatoria", "convocatorias", "fomento", "fomentos", "incentivo", "incentivos",
    "concurso", "concursos", "premio", "premios", "residencia", "residencias", "mecenazgo", "mecenazgos",
    "subsidio", "subsidios", "llamado", "llamados", "postulacion", "postulaciones", "inscripcion",
    "inscripciones", "ayuda economica", "apoyo economico", "financiamiento",
    "grant", "grants", "fellowship", "residency", "open call", "call for", "funding", "festival",
    "edital", "bolsa", "prize", "award", "apply", "application",
]

# Sinónimos para que la búsqueda no sea literal (ES / EN / PT / FR).
# Si una palabra buscada pertenece a un grupo, también se aceptan las demás del grupo.
SINONIMOS = [
    ["beca", "becas", "becario", "scholarship", "fellowship", "bolsa", "bourse", "estimulo", "estimulos"],
    ["fomento", "fomentar", "apoyo", "apoyos", "ayuda", "ayudas", "subsidio", "subsidios", "subvencion",
     "subvenciones", "financiamiento", "financiacion", "incentivo", "incentivos", "fondo", "fondos",
     "funding", "fund", "grant", "grants", "aide", "aides", "edital", "editais"],
    ["convocatoria", "convocatorias", "llamado", "llamados", "open call", "call", "calls", "appel",
     "appels", "edital", "editais", "postulacion", "postulaciones", "inscripcion", "inscripciones"],
    ["concurso", "concursos", "premio", "premios", "certamen", "competencia", "contest", "prize",
     "award", "awards", "competition", "prix", "premio"],
    ["mecenazgo", "mecenazgos", "patrocinio", "sponsorship", "mecenat", "patronage"],
    ["residencia", "residencias", "residency", "residencies", "residence", "estancia", "residencia artistica"],
    ["educacion", "educativo", "educativa", "educativos", "ensenanza", "pedagogia", "pedagogico",
     "formacion", "aprendizaje", "docente", "docentes", "escuela", "education", "educational",
     "learning", "teaching", "educacao", "mediacion"],
    ["portal", "plataforma", "digital", "online", "en linea", "web", "virtual", "platform", "internet"],
    ["musica", "musical", "musico", "musicos", "music", "musique", "sonido", "sound", "compositor"],
    ["danza", "danzas", "baile", "coreografia", "dance", "danse", "danca", "coreografo"],
    ["teatro", "teatral", "artes escenicas", "escenico", "escenica", "theatre", "theater",
     "performing", "theatre", "circo", "circus"],
    ["cine", "film", "films", "audiovisual", "cinema", "pelicula", "peliculas", "video", "documental"],
    ["artes visuales", "visual", "pintura", "escultura", "arte contemporaneo", "arts plastiques",
     "artes plasticas", "visual arts"],
    ["literatura", "libro", "libros", "escritura", "escritor", "escritores", "writing", "writer",
     "writers", "poesia", "novela", "book", "books", "livro"],
    ["emprendimiento", "emprender", "emprendedor", "startup", "empresa", "industrias creativas",
     "economia creativa", "creative industries", "economia criativa"],
    ["innovacion", "tecnologia", "tecnologico", "innovation", "technology", "multimedia"],
    ["musicas del mundo", "musica del mundo", "world music", "global music", "fusion", "musica de raiz",
     "musicas de raiz", "folk", "folklore", "musique du monde", "musicas tradicionales", "roots"],
    ["arte sonoro", "sound art", "paisaje sonoro", "soundscape", "electroacustica", "electroacoustic",
     "musica experimental", "experimental music", "ambient", "art sonore"],
    ["percusion", "percussion", "percusionista", "percussionist", "instrumental", "instrumentista"],
    ["bienestar", "salud", "arte y salud", "arts and health", "wellbeing", "well-being", "terapia",
     "terapeutico", "musicoterapia", "music therapy", "meditacion", "sound healing"],
    ["festival", "festivales", "concierto", "conciertos", "showcase", "showcases", "escenario",
     "line-up", "lineup", "apply to play", "call for artists", "call for musicians", "artist submissions",
     "booking", "fiesta", "encuentro", "ciclo", "gira", "presentacion en vivo", "en vivo"],
    ["jazz", "improvisacion", "improvisation", "improvised music", "musica improvisada", "jazzahead"],
    ["musica medicina", "canto medicina", "medicine music", "musica sagrada", "sacred music", "kirtan",
     "mantra", "mantras", "cantos sagrados", "musica devocional", "devotional", "ceremonia",
     "ceremonial", "musica espiritual", "spiritual", "yoga festival", "festival de yoga", "retiro", "retreat",
     "consciente", "conscious", "ecstatic dance", "danza extatica"],
    ["internacional", "international", "movilidad", "mobility", "circulacion", "circulation",
     "intercambio", "exchange", "viaje", "travel"],
]

# Textos de menú o botones genéricos que no son convocatorias.
TEXTOS_DE_MENU = {
    "ver actividad", "saber mas", "about us", "history", "donate to res artis", "view project",
    "open calls", "acceder", "siguiente", "internships", "our vision mission & values",
    "residency profiles", "res artis team", "residency funding", "hacé click aquí para suscribirte",
}

# Dominios de botones de compartir y redes: no son convocatorias.
DOMINIOS_EXCLUIDOS = ("facebook.com", "twitter.com", "x.com", "instagram.com", "linkedin.com",
                      "whatsapp.com", "wa.me", "t.me", "pinterest.com", "tiktok.com", "youtube.com")

# Perfil personal para ordenar por afinidad. Editable en perfil.json (lista de palabras).
# Sin perfil, los resultados no se reordenan por afinidad. El perfil personal va en
# perfil.json LOCAL (no se sube al repositorio, ver .gitignore).
PERFIL_DEFECTO = []


def cargar_perfil():
    ruta = os.path.join(HERE, "perfil.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            return [normalizar(p) for p in json.load(f)]
    except Exception:
        return [normalizar(p) for p in PERFIL_DEFECTO]


PERFIL = []  # se carga en main(), cuando ya existe normalizar()

_cache = {}
_cache_lock = threading.Lock()
_robots = {}


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto or "")
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texto).lower().strip()


class LectorLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._texto = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                self._href = href
                self._texto = []

    def handle_data(self, data):
        if self._href is not None:
            self._texto.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            texto = re.sub(r"\s+", " ", "".join(self._texto)).strip()
            self.links.append((self._href, texto))
            self._href = None


def permitido_por_robots(url):
    partes = urllib.parse.urlparse(url)
    base = f"{partes.scheme}://{partes.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                rp.parse(r.read().decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            # Sin robots.txt (404) se considera permitido; otros errores, sin permiso explícito.
            if e.code == 404:
                rp.parse([])
            else:
                rp = None
        except Exception:
            rp = None
        _robots[base] = rp
    rp = _robots[base]
    # Si no se pudo leer robots.txt, no hay una prohibición explícita: se intenta la página.
    return True if rp is None else rp.can_fetch(USER_AGENT, url)


def descargar(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        tipo = r.headers.get("Content-Type", "")
        if "html" not in tipo and tipo:
            raise ValueError("no es una página HTML")
        return r.read(2_000_000).decode("utf-8", "replace"), r.geturl()


def raices(palabra):
    """Variantes simples de una palabra: plural y singular."""
    variantes = {palabra}
    if len(palabra) > 4:
        if palabra.endswith("es"):
            variantes.add(palabra[:-2])
        if palabra.endswith("s"):
            variantes.add(palabra[:-1])
    return variantes


def alternativas(token):
    """Todas las formas aceptadas para una palabra buscada: ella misma, sus variantes y sus sinónimos."""
    base = raices(token)
    alts = set(base)
    for grupo in SINONIMOS:
        grupo_norm = {normalizar(p) for p in grupo}
        # Solo se expande desde la palabra buscada, sin encadenar grupos.
        if base & grupo_norm:
            for p in grupo_norm:
                alts |= raices(p)
    return alts


def unidades_consulta(consulta_tokens):
    """Agrupa las palabras buscadas que forman una frase de los sinónimos (ej. 'world music')."""
    frases = sorted({normalizar(p) for g in SINONIMOS for p in g if " " in p},
                    key=lambda f: -len(f.split()))
    tokens = list(consulta_tokens)
    unidades = []
    i = 0
    while i < len(tokens):
        for frase in frases:
            partes = frase.split()
            if tokens[i:i + len(partes)] == partes:
                unidades.append(frase)
                i += len(partes)
                break
        else:
            unidades.append(tokens[i])
            i += 1
    return unidades


def coincide_consulta(blanco, consulta_tokens):
    """Cada palabra o frase buscada tiene que aparecer (ella o un sinónimo) al inicio de alguna palabra del texto."""
    for token in unidades_consulta(consulta_tokens):
        if not any(re.search(r"\b" + re.escape(a), blanco) for a in alternativas(token)):
            return False
    return True


def coincide(texto, href, consulta_tokens):
    if any(d in href.lower() for d in DOMINIOS_EXCLUIDOS):
        return False
    blanco = normalizar(texto + " " + href)
    if consulta_tokens and not coincide_consulta(blanco, consulta_tokens):
        return False
    return any(p in blanco for p in PALABRAS_CONVOCATORIA)


def afinidad(texto):
    blanco = normalizar(texto)
    return sum(1 for p in PERFIL if p and p in blanco)


def cerrada(texto):
    return "cerrad" in normalizar(texto)


CATEGORIAS = {
    "Becas": ["beca", "becas", "scholarship", "grant", "grants", "fellowship"],
    "Incentivos": ["incentivo", "incentivos", "subsidio", "subsidios", "apoyo economico", "ayuda economica"],
    "Concursos": ["concurso", "concursos", "premio", "premios", "prize", "award"],
    "Convocatorias": ["convocatoria", "convocatorias", "open call", "call for", "llamado", "llamados", "edital"],
    "Fomentos y mecenazgos": ["fomento", "fomentos", "mecenazgo", "mecenazgos", "funding", "financiamiento"],
    "Residencias": ["residencia", "residencias", "residency"],
}


# Disciplinas artísticas: se etiqueta cada resultado según las palabras de su título y link.
DISCIPLINAS = {
    "Música": ["musica", "music", "musical", "sonido", "sound", "compositor", "composicion", "instrumento", "handpan", "orquesta", "jazz", "canto", "audio"],
    "Danza": ["danza", "dance", "coreografia", "choreograph", "coreograf", "bailarin", "dancer"],
    "Teatro y performance": ["teatro", "theatre", "theater", "performance", "performing", "playwright", "dramaturgia", "escenic", "actuacion", "circo", "circus"],
    "Cine y audiovisual": ["cine", "film", "cinema", "audiovisual", "screenwriting", "guion", "guionista", "documental", "documentary", "video", "serie", "series"],
    "Artes visuales": ["artes visuales", "visual art", "visual arts", "pintura", "painting", "escultura", "sculpture", "arte contemporaneo", "instalacion", "grabado", "printmaking", "ceramica", "ceramic", "mural"],
    "Fotografía": ["fotografia", "photography", "fotograf", "photo"],
    "Literatura": ["literatura", "literature", "escritura", "writing", "writer", "escritor", "poesia", "poetry", "novela", "novel", "cuento", "narrativa", "libro", "book", "traduccion", "translation"],
    "Diseño": ["diseno", "design", "disenador", "tipografia", "typography", "arquitectura", "architecture"],
    "Arte digital y multimedia": ["arte digital", "digital art", "multimedia", "media art", "interactivo", "interactive", "new media", "realidad virtual", "videojuego", "games"],
}


def disciplinas_de(texto):
    blanco = normalizar(texto)
    return [disc for disc, palabras in DISCIPLINAS.items()
            if any(re.search(r"\b" + re.escape(p) + r"\b", blanco) for p in palabras)]


def categorias_de(texto):
    blanco = normalizar(texto)
    return [cat for cat, palabras in CATEGORIAS.items()
            if any(re.search(r"\b" + re.escape(p) + r"\b", blanco) for p in palabras)]


def buscar_en_fuente(fuente, consulta_tokens, limite=30):
    if not permitido_por_robots(fuente["url"]):
        return [], {"ok": False, "error": "bloqueado por robots.txt"}
    try:
        html, final = descargar(fuente["url"])
    except Exception as e:
        return [], {"ok": False, "error": str(e)[:160] or "sin respuesta"}

    lector = LectorLinks()
    try:
        lector.feed(html)
    except Exception:
        pass

    vistos = set()
    resultados = []
    for href, texto in lector.links:
        absoluto = urllib.parse.urljoin(final, href)
        if not absoluto.startswith(("http://", "https://")) or absoluto in vistos:
            continue
        if not texto or len(texto) < 15:
            continue
        if normalizar(texto) in TEXTOS_DE_MENU:
            continue
        if not coincide(texto, absoluto, consulta_tokens):
            continue
        if cerrada(texto):
            continue
        vistos.add(absoluto)
        resultados.append({
            "fuente": fuente["nombre"],
            "grupo": fuente["grupo"],
            "titulo": texto[:200],
            "url": absoluto,
            "afinidad": afinidad(texto + " " + absoluto),
            "categorias": categorias_de(texto + " " + absoluto),
            "disciplinas": disciplinas_de(texto + " " + absoluto),
        })
        if len(resultados) >= limite:
            break
    return resultados, {"ok": True, "encontrados": len(resultados)}


def buscar(consulta):
    tokens = [t for t in normalizar(consulta).split() if len(t) > 1]
    clave = " ".join(tokens)
    ahora = time.time()
    with _cache_lock:
        previo = _cache.get(clave)
        if previo and ahora - previo[0] < CACHE_SEGUNDOS:
            return previo[1]

    resultados, estados = [], []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futuros = [(f, pool.submit(buscar_en_fuente, f, tokens)) for f in FUENTES]
        for fuente, futuro in futuros:
            res, estado = futuro.result()
            resultados.extend(res)
            estados.append({"fuente": fuente["nombre"], **estado})

    resultados.sort(key=lambda r: r["afinidad"], reverse=True)
    salida = {"consulta": consulta, "resultados": resultados, "fuentes": estados,
              "consultado": time.strftime("%Y-%m-%d %H:%M")}
    with _cache_lock:
        _cache[clave] = (ahora, salida)
    return salida


class Manejador(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(HERE, "docs"), **kwargs)

    def do_GET(self):
        partes = urllib.parse.urlparse(self.path)
        if partes.path == "/api/buscar":
            consulta = urllib.parse.parse_qs(partes.query).get("q", [""])[0].strip()
            if consulta and len(consulta) < 2:
                return self._json({"error": "Escribí al menos 2 letras, o dejá vacío para usar tu perfil."}, 400)
            return self._json(buscar(consulta))
        if partes.path == "/api/fuentes":
            return self._json({"fuentes": FUENTES})
        if partes.path in ("/", ""):
            self.path = "/index.html"
        return super().do_GET()

    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, formato, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), formato % args))


def main():
    global PERFIL
    PERFIL = cargar_perfil()
    # Por defecto solo la propia PC puede entrar. Con --red (o HOST=0.0.0.0) queda
    # accesible desde la red Wi-Fi, por ejemplo para el celular. No tiene contraseña:
    # usar --red solo en una red de confianza.
    en_red = "--red" in sys.argv or os.environ.get("HOST") == "0.0.0.0"
    host = "0.0.0.0" if en_red else "127.0.0.1"
    servidor = ThreadingHTTPServer((host, PUERTO), Manejador)
    if en_red:
        try:
            ip_local = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip_local = "<IP de tu PC, ver con ipconfig>"
        print(f"Buscador de becas en http://127.0.0.1:{PUERTO}  y en la red local: http://{ip_local}:{PUERTO}")
        print("ATENCIÓN: accesible desde la red Wi-Fi, sin contraseña. Cerralo al terminar.")
    else:
        print(f"Buscador de becas en http://127.0.0.1:{PUERTO}  (solo esta PC)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
