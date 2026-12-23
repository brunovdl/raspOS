// Conta à barra do raspOS o que está aberto e faz o que ela pede. A conversa passa por raspos-navegador-ponte.
let porta, espera;

async function ativa() {
  const js = await chrome.windows.getAll({windowTypes: ["normal"], populate: true});
  const j = js.find(j => j.focused) || js[0];
  return {j, js, aba: j && j.tabs.find(t => t.active)};
}

async function estado() {
  const {j, js, aba} = await ativa();
  if (!aba) return;
  const url = aba.pendingUrl || aba.url || "";
  const [zoom, fav] = await Promise.all([
    chrome.tabs.getZoom(aba.id).catch(() => 1),
    url ? chrome.bookmarks.search({url}).catch(() => []) : []]);
  porta.postMessage({
    tipo: "estado", zoom, favorito: fav.length > 0, barra: aba.height ? j.height - aba.height : 0,
    abas: js.flatMap(j => j.tabs).map(t => ({
      id: t.id, ativa: t.id === aba.id, titulo: (t.title || "").slice(0, 200),
      url: (t.pendingUrl || t.url || "").slice(0, 2000), carregando: t.status === "loading"}))});
}
const avisar = () => { clearTimeout(espera); espera = setTimeout(() => estado().catch(() => {}), 120); };

const sites = l => l.filter(i => i.url && /^(https?|file):/.test(i.url)).map(i => ({titulo: i.title || i.url, url: i.url, id: i.id}));

const FAZER = {
  estado: avisar,
  async ir({url}) { const {aba} = await ativa(); await chrome.tabs.update(aba.id, {url}); },
  async pesquisar({texto}) { const {aba} = await ativa(); await chrome.search.query({text: texto, tabId: aba.id}); },
  async voltar() { const {aba} = await ativa(); await chrome.tabs.goBack(aba.id); },
  async avancar() { const {aba} = await ativa(); await chrome.tabs.goForward(aba.id); },
  async recarregar() { const {aba} = await ativa(); await chrome.tabs.reload(aba.id); },
  async nova({url}) { await chrome.tabs.create(url ? {url} : {}); },
  async trocar({aba}) { const t = await chrome.tabs.update(aba, {active: true}); await chrome.windows.update(t.windowId, {focused: true}); },
  fechar: ({abas}) => chrome.tabs.remove(abas),
  async zoom({passo}) {
    const {aba} = await ativa(), n = [.25, .33, .5, .67, .75, .8, .9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3];
    const z = await chrome.tabs.getZoom(aba.id);
    const novo = passo > 0 ? n.find(v => v > z + .01) : n.findLast(v => v < z - .01);
    if (novo) await chrome.tabs.setZoom(aba.id, novo);
    avisar();
  },
  async favoritar() {
    const {aba} = await ativa(), ja = await chrome.bookmarks.search({url: aba.url});
    if (ja.length) await Promise.all(ja.map(f => chrome.bookmarks.remove(f.id)));
    else await chrome.bookmarks.create({title: aba.title, url: aba.url});
    avisar();
  },
  async tirar({id}) { await chrome.bookmarks.remove(id); avisar(); },
  // Os pedidos abaixo devolvem uma lista
  async sugestoes({texto}) {
    const [f, h] = await Promise.all([
      texto ? chrome.bookmarks.search(texto) : chrome.bookmarks.getRecent(4),
      chrome.history.search({text: texto, maxResults: 12, startTime: 0})]);
    const vistos = new Set();
    return [...sites(f).map(i => ({...i, favorito: true})), ...sites(h)]
      .filter(i => { const c = i.url.replace(/[#/]+$/, ""); return !vistos.has(c) && vistos.add(c); }).slice(0, 8);
  },
  favoritos: async () => sites(await chrome.bookmarks.getRecent(100)),
  historico: async () => sites(await chrome.history.search({text: "", maxResults: 60, startTime: 0})),
  baixados: async () => (await chrome.downloads.search({orderBy: ["-startTime"], limit: 30})).filter(d => d.filename).map(d => ({
    arquivo: d.filename, estado: d.state, existe: d.exists, recebido: d.bytesReceived, total: d.totalBytes})),
};

function ligar() {
  porta = chrome.runtime.connectNative("raspos.navegador");
  porta.onMessage.addListener(async m => {
    try {
      const r = await FAZER[m.faz](m);
      if (m.id) porta.postMessage({tipo: "resposta", id: m.id, itens: r});
    } catch (e) {
      porta.postMessage({tipo: "erro", id: m.id, faz: m.faz, erro: String(e)});
    }
  });
  porta.onDisconnect.addListener(() => { void chrome.runtime.lastError; setTimeout(ligar, 5000); });
  avisar();
}

for (const e of [chrome.tabs.onUpdated, chrome.tabs.onActivated, chrome.tabs.onRemoved, chrome.tabs.onCreated,
                 chrome.tabs.onReplaced, chrome.tabs.onZoomChange, chrome.windows.onFocusChanged, chrome.windows.onBoundsChanged])
  e.addListener(avisar);
ligar();
