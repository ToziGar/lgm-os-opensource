// Orbit con la cara de LGM-OS: «bajar la app» lleva a LGM Connect (que trae Orbit dentro) y la
// interfaz dice Orbit donde el programa de base dice Fluxer. Solo los textos de la interfaz:
// los mensajes de la gente y el crédito a Fluxer Labs (lo exige su licencia) no se tocan.
(() => {
  const DESTINO = 'https://lgm-os.com/descargar#connect'
  const TEXTOS = {
    es: ['Descargar LGM Connect', 'Consigue LGM Connect: Orbit y tu NAS en una app para el ordenador y el móvil.'],
    en: ['Download LGM Connect', 'Get LGM Connect: Orbit and your NAS in one app for your computer and phone.'],
    de: ['LGM Connect herunterladen', 'Hol dir LGM Connect: Orbit und dein NAS in einer App für Computer und Handy.'],
    fr: ['Télécharger LGM Connect', 'Installe LGM Connect : Orbit et ton NAS dans une app pour ordinateur et mobile.'],
    it: ['Scarica LGM Connect', "Scarica LGM Connect: Orbit e il tuo NAS in un'app per computer e telefono."],
    pt: ['Transferir LGM Connect', 'Instala o LGM Connect: o Orbit e o teu NAS numa app para computador e telemóvel.'],
    br: ['Baixar LGM Connect', 'Baixe o LGM Connect: o Orbit e seu NAS em um app para computador e celular.'],
  }
  const BOTON_LATERAL = '[data-flx^="app.sidebar-nav.download-button.button"]'
  const AVISO = '[data-flx="app.nagbar-content.container"]'
  const MARCA_DEL_AVISO = '[data-flx^="app.app-layout.nagbars.desktop-download-nagbar"]'
  const NO_TOCAR = 'script,style,textarea,input,code,pre,[contenteditable],[data-flx^="channel."]'
  const MARCA_AJENA = /\bFluxer\b(?! Labs)/g

  const idioma = () => {
    const lang = (document.documentElement.lang || navigator.language || 'en').toLowerCase()
    if (lang === 'pt-br') return 'br'
    const base = lang.slice(0, 2)
    return base in TEXTOS ? base : 'en'
  }

  const avisoDeBajar = (el) => {
    const aviso = el.closest(AVISO)
    return aviso && aviso.querySelector(MARCA_DEL_AVISO) ? aviso : null
  }

  const esParaBajar = (objetivo) => {
    if (!(objetivo instanceof Element)) return false
    if (objetivo.closest(BOTON_LATERAL)) return true
    return Boolean(objetivo.closest('[data-flx^="app.nagbar-button"]') && avisoDeBajar(objetivo))
  }

  const abrir = (evento) => {
    evento.preventDefault()
    evento.stopImmediatePropagation()
    window.open(DESTINO, '_blank', 'noopener,noreferrer')
  }

  window.addEventListener('click', (e) => { if (esParaBajar(e.target)) abrir(e) }, true)
  window.addEventListener('keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && esParaBajar(e.target)) abrir(e)
  }, true)

  // React guarda sus nodos de texto: se cambia su valor, nunca se sustituyen (lo rompería al repintar).
  const ponerTexto = (el, texto) => {
    const nodos = [...el.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE)
    if (nodos.length === 0 || el.textContent === texto) return
    nodos.forEach((n, i) => { n.nodeValue = i === 0 ? texto : '' })
  }

  const cambiarMarca = (raiz) => {
    const recorrido = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT)
    for (let n = recorrido.nextNode(); n; n = recorrido.nextNode()) {
      if (!MARCA_AJENA.test(n.nodeValue)) continue
      MARCA_AJENA.lastIndex = 0
      if (n.parentElement && !n.parentElement.closest(NO_TOCAR)) n.nodeValue = n.nodeValue.replace(MARCA_AJENA, 'Orbit')
    }
    MARCA_AJENA.lastIndex = 0
  }

  let etiquetaOriginal = null
  const rotular = () => {
    const [etiqueta, frase] = TEXTOS[idioma()]
    const boton = document.querySelector(BOTON_LATERAL)
    if (boton && boton.getAttribute('aria-label') !== etiqueta) {
      etiquetaOriginal = boton.getAttribute('aria-label')
      boton.setAttribute('aria-label', etiqueta)
    }
    const marca = document.querySelector(MARCA_DEL_AVISO)
    const mensaje = marca && avisoDeBajar(marca)?.querySelector('[data-flx="app.nagbar-content.message"]')
    if (mensaje) ponerTexto(mensaje, frase)
    if (!etiquetaOriginal) return
    for (const el of document.querySelectorAll('[role="tooltip"], [class*="tooltip" i]')) {
      if (el.textContent === etiquetaOriginal) ponerTexto(el, etiqueta)
    }
  }

  // Una pasada por fotograma, y solo sobre lo que ha cambiado: el chat añade nodos sin parar.
  const cambiados = new Set()
  let pendiente = false
  const pasada = () => {
    pendiente = false
    for (const raiz of cambiados) if (raiz.isConnected) cambiarMarca(raiz)
    cambiados.clear()
    rotular()
  }
  new MutationObserver((cambios) => {
    for (const c of cambios) {
      if (c.type === 'characterData') { if (c.target.parentNode) cambiados.add(c.target.parentNode) }
      else c.addedNodes.forEach((n) => { const r = n.nodeType === Node.TEXT_NODE ? n.parentNode : n; if (r) cambiados.add(r) })
    }
    if (!pendiente) { pendiente = true; requestAnimationFrame(pasada) }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true })
  cambiarMarca(document.body)
  rotular()
})()
