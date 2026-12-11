"""Agentes de X para las cuentas de nicho de Isaías (curiosidades, mascotas, excavaciones).

Cada cuenta publica 3 veces al día con su propio tema. Uso:
    python nichos.py <cuenta>        # curiosidades | mascotas | excavaciones | todas
Variables de entorno por cuenta (secretos de GitHub), con PREFIJO = CUR | MAS | EXC:
    X_<PREFIJO>_API_KEY, X_<PREFIJO>_API_SECRET, X_<PREFIJO>_ACCESS_TOKEN, X_<PREFIJO>_ACCESS_SECRET
Comunes: GEMINI_API_KEY (texto), PEXELS_API_KEY (fotos gratis; mascotas y excavaciones).
Si una cuenta no tiene sus claves, se salta sin error. SOLO_PRUEBA=1 genera sin publicar.
No toca nada de @IAautonomosES (agente.py).
"""
import datetime, json, os, random, re, sys, time, urllib.parse, urllib.request
from requests_oauthlib import OAuth1Session

import agente  # reutiliza Gemini, contexto de fecha y verificación de época del año

USADOS = "nichos_usados.json"

CUENTAS = {
    "curiosidades": {
        "prefijo": "CUR",
        "persona": ("Eres el community manager de la cuenta de X «Sabías Que Curiosidades» (España): datos curiosos y "
                    "sorprendentes, contados de forma clara y con gancho."),
        "temas": [
            "el cuerpo humano", "animales sorprendentes", "el espacio y los planetas", "la historia antigua",
            "inventos y tecnología", "el océano", "la comida y su origen", "récords de la naturaleza",
            "el cerebro y la memoria", "la Tierra y los volcanes", "insectos increíbles", "civilizaciones perdidas",
            "la física del día a día", "plantas asombrosas", "idiomas y palabras", "el clima extremo",
        ],
        "formatos": [
            "un dato curioso que empiece por «¿Sabías que…?» y una frase que explique por qué ocurre",
            "un mini hilo de una sola publicación con 3 datos cortos numerados (1. 2. 3.) sobre el tema",
            "un dato sorprendente y termina con una pregunta a la audiencia para que respondan",
        ],
        "reglas": ("Solo datos REALES, conocidos y comprobables; si dudas de un número, no lo pongas. "
                   "Máximo 2 hashtags (#curiosidades #sabiasque u otro del tema), máximo 2 emojis."),
        "foto": None,
        "verificar_datos": True,
    },
    "mascotas": {
        "prefijo": "MAS",
        "persona": ("Eres el community manager de la cuenta de X «Viaje Seguro Mascotas» (España), que quiere atraer a "
                    "amantes de los animales y futuros clientes de una tienda de mascotas. Contenido de perros, gatos, "
                    "conejos, hámsters, cobayas, pájaros, peces y tortugas: ternura, humor, curiosidades y cuidados básicos."),
        "temas": [
            "perros", "gatos", "cachorros", "gatitos", "conejos", "hámsters", "cobayas", "pájaros", "peces",
            "tortugas", "viajar en coche con tu perro", "juguetes y juego", "el paseo", "el descanso de tu mascota",
            "la higiene básica de tu mascota", "mascotas y Navidad",
        ],
        "formatos": [
            "un consejo útil y sencillo de cuidado básico (nada veterinario ni de medicamentos ni dietas)",
            "un texto tierno o gracioso que acompañe a una foto de la mascota, y pide que comenten el nombre de la suya",
            "una curiosidad real sobre ese animal y una pregunta a la audiencia",
        ],
        "reglas": ("Sin enlaces, precios, marcas ni productos; no vendas nada todavía. Nada de consejos veterinarios: "
                   "si hace falta, recomienda consultar al veterinario. Máximo 2 hashtags (#mascotas u otro del animal), "
                   "máximo 2 emojis."),
        "foto": {
            "perros": "dog", "gatos": "cat", "cachorros": "puppy", "gatitos": "kitten", "conejos": "rabbit",
            "hámsters": "hamster", "cobayas": "guinea pig", "pájaros": "parakeet bird", "peces": "aquarium fish",
            "tortugas": "turtle pet", "viajar en coche con tu perro": "dog in car", "juguetes y juego": "dog playing toy",
            "el paseo": "dog walk", "el descanso de tu mascota": "sleeping cat", "la higiene básica de tu mascota":
            "dog bath", "mascotas y Navidad": "dog christmas",
        },
        "verificar_datos": True,
    },
    "excavaciones": {
        "prefijo": "EXC",
        "persona": ("Eres el community manager de la cuenta de X de «Excavaciones Romano», microexcavación con "
                    "miniexcavadora en Jerez de la Frontera (Cádiz): miniexcavadora de 1.000 kg y menos de 1 m de ancho "
                    "que entra por puertas y patios, hasta 1,76 m de profundidad, cucharón estrecho de 20 cm, barrena y "
                    "martillo hidráulico. Servicios: microzanjas (riego, agua, luz, fibra), limpieza de parcelas, hoyos "
                    "para vallado y árboles, levantar soleras. Lema: «Llegamos donde otros no caben»."),
        "temas": [
            "humor de obra con estructura situación → remate", "zanjas para riego o fibra", "hoyos para vallado",
            "plantar árboles con barrena", "limpieza de parcelas", "levantar soleras y picar con martillo",
            "acceso por puertas estrechas y patios", "consejo antes de hacer una obra en el jardín",
            "curiosidad sobre maquinaria de obra", "pregunta a la gente del sector", "obras en el campo de Jerez y Cádiz",
            "piscinas, fosas y arquetas pequeñas",
        ],
        "formatos": [
            "un consejo práctico de obra con un toque de gracia",
            "humor de obra original: una situación de cliente o de obra y un remate gracioso (sin burlarse de nadie real)",
            "una pregunta o encuesta al público del sector o a quien vaya a hacer una obra, y al final: "
            "«Presupuesto gratis por WhatsApp 693 32 32 94»",
        ],
        "reglas": ("Sin precios cerrados, sin prometer fechas y sin mencionar portes ni camiones. Sin palabrotas. "
                   "Máximo 2 hashtags (#Jerez #miniexcavadora u otro de obra), máximo 2 emojis. No uses enlaces."),
        "foto": {"*": ["mini excavator", "excavator digging", "small excavator", "construction site excavator",
                       "trench digging", "excavator bucket"]},
        "verificar_datos": False,
    },
}


def cargar_usados():
    try:
        return json.load(open(USADOS))
    except Exception:
        return {}


def guardar_usados(u):
    json.dump(u, open(USADOS, "w"), ensure_ascii=False, indent=1)


def gemini(prompt, timeout=180):
    agente.MODELOS = agente.MODELOS or agente.elegir_modelos()
    ultimo = None
    for modelo in agente.MODELOS + agente.MODELOS:  # 2 vueltas por si Gemini está saturado
        try:
            req = urllib.request.Request(
                f"{agente.API}/models/{modelo}:generateContent",
                data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode(),
                headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)["candidates"][0]["content"]["parts"][0]["text"].strip().strip('"').strip()
        except Exception as e:
            ultimo = e
            print(f"Gemini {modelo} falló ({e}); reintento")
            time.sleep(15)
    raise RuntimeError(f"Gemini no responde: {ultimo}")


def redactar(c, tema, franja, recientes):
    prompt = agente.contexto_fecha() + c["persona"] + (
        f" Escribe UN solo post para X sobre: {tema}. Formato: {c['formatos'][franja]}. "
        "La primera frase tiene que enganchar. Español de España, tono cercano, MÁXIMO 250 caracteres en total. "
        + c["reglas"] +
        " No repitas ninguna de estas publicaciones recientes ni su idea: " + " | ".join(recientes[-15:]) +
        " Devuelve SOLO el texto del post."
    )
    return gemini(prompt)


def datos_correctos(texto):
    """Segundo agente: comprueba que los datos son ciertos. Ante la duda, no se publica."""
    r = gemini("Eres un verificador de datos estricto. ¿Todas las afirmaciones de hecho de este texto son correctas y "
               "ampliamente aceptadas? Responde solo SI o NO y, si es NO, una frase con el error.\n\nTexto: " + texto, 90)
    print("Verificador de datos:", r)
    return r.upper().startswith("SI") or r.upper().startswith("SÍ")


def verificar(t):
    p = agente.verificar(t)
    if t.count("#") > 2 and "demasiados hashtags" not in p:
        p.append("demasiados hashtags")
    return p


def buscar_foto(c, tema, usados):
    """Foto vertical u horizontal gratuita de Pexels que no se haya usado antes. Devuelve (bytes, id) o (None, None)."""
    if not c["foto"] or not os.environ.get("PEXELS_API_KEY"):
        return None, None
    consultas = c["foto"].get(tema) or c["foto"].get("*") or []
    consultas = [consultas] if isinstance(consultas, str) else list(consultas)
    random.shuffle(consultas)
    vistos = set(usados.get("fotos", []))
    for q in consultas:
        for pagina in (random.randint(1, 5), 1):
            url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
                {"query": q, "per_page": 40, "page": pagina})
            req = urllib.request.Request(url, headers={"Authorization": os.environ["PEXELS_API_KEY"]})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    fotos = json.load(r).get("photos", [])
            except Exception as e:
                print("Pexels falló:", e)
                return None, None
            libres = [f for f in fotos if str(f["id"]) not in vistos]
            if libres:
                f = random.choice(libres[:15])
                with urllib.request.urlopen(f["src"]["large"], timeout=60) as r:
                    return r.read(), str(f["id"])
    return None, None


def sesion(pref):
    return OAuth1Session(os.environ[f"X_{pref}_API_KEY"], os.environ[f"X_{pref}_API_SECRET"],
                         os.environ[f"X_{pref}_ACCESS_TOKEN"], os.environ[f"X_{pref}_ACCESS_SECRET"])


def subir_foto(x, datos):
    """Sube la imagen (endpoint v2 de X; si no existe, el v1.1 antiguo). Devuelve el media_id."""
    r = x.post("https://api.x.com/2/media/upload", files={"media": ("foto.jpg", datos, "image/jpeg")},
               data={"media_category": "tweet_image"})
    if r.ok:
        return r.json().get("data", {}).get("id") or r.json().get("media_id_string")
    print("Subida v2 falló", r.status_code, r.text[:300], "; pruebo v1.1")
    r = x.post("https://upload.twitter.com/1.1/media/upload.json", files={"media": datos})
    r.raise_for_status()
    return r.json()["media_id_string"]


def publicar(pref, texto, foto):
    x = sesion(pref)
    cuerpo = {"text": texto}
    if foto:
        try:
            cuerpo["media"] = {"media_ids": [subir_foto(x, foto)]}
        except Exception as e:
            print("No se pudo subir la foto, publico solo texto:", e)
    r = x.post("https://api.x.com/2/tweets", json=cuerpo)
    print(r.status_code, r.text)
    r.raise_for_status()


def ejecutar(nombre, usados):
    c = CUENTAS[nombre]
    pref = c["prefijo"]
    if not all(os.environ.get(f"X_{pref}_{k}") for k in ("API_KEY", "API_SECRET", "ACCESS_TOKEN", "ACCESS_SECRET")):
        print(f"[{nombre}] sin claves de X todavía: se salta.")
        return
    u = usados.setdefault(nombre, {})
    franja = agente.turno()
    dia = datetime.date.today().toordinal()
    tema = c["temas"][(dia * 3 + franja) % len(c["temas"])]
    recientes = u.get("textos", [])
    print(f"[{nombre}] tema: {tema} | franja {franja}")
    texto = None
    for intento in range(4):
        try:
            borrador = redactar(c, tema, franja, recientes)
        except Exception as e:
            print("Fallo al redactar:", e)
            continue
        problemas = verificar(borrador)
        if problemas == ["más de 280 caracteres"]:
            try:
                corto = agente.acortar(borrador)
                if not verificar(corto):
                    borrador, problemas = corto, []
            except Exception as e:
                print("No se pudo acortar:", e)
        if not problemas and c["verificar_datos"] and not datos_correctos(borrador):
            problemas = ["dato dudoso"]
        print(f"Borrador {intento+1}: {borrador}\nProblemas: {problemas or 'ninguno'}")
        if not problemas:
            texto = borrador
            break
    if not texto:
        print(f"[{nombre}] ningún borrador pasó la verificación; no se publica.")
        return
    foto, foto_id = buscar_foto(c, tema, u)
    print(f"[{nombre}] foto:", foto_id or "sin foto")
    if os.environ.get("SOLO_PRUEBA") == "1":
        print("Modo prueba: no se publica.")
        return
    publicar(pref, texto, foto)
    u["textos"] = (recientes + [texto])[-60:]
    if foto_id:
        u["fotos"] = (u.get("fotos", []) + [foto_id])[-500:]


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    pedido = sys.argv[1] if len(sys.argv) > 1 else "todas"
    nombres = list(CUENTAS) if pedido == "todas" else [pedido]
    usados = cargar_usados()
    fallos = 0
    for n in nombres:
        try:
            ejecutar(n, usados)
        except Exception as e:  # una cuenta que falla no frena a las demás
            fallos += 1
            print(f"[{n}] error: {e}")
        guardar_usados(usados)
    if fallos == len(nombres):
        sys.exit(1)
