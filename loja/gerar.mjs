// Gera o catálogo e os ícones da RaspOStore em overlay/usr/local/share/raspos/loja.
// Uso: node loja/gerar.mjs <saída de "dietpi-software list --machine-readable">   (precisa de internet e ffmpeg)
import fs from "fs"; import os from "os"; import path from "path"; import { execFileSync } from "child_process"; import { fileURLToPath } from "url";
const aqui = path.dirname(fileURLToPath(import.meta.url)), saida = path.join(aqui, "../overlay/usr/local/share/raspos/loja");
const AVISOS = {
  "@dns": "Depois de instalar, aponte o DNS do seu roteador para este aparelho.",
  "@tela": "Feito para telas grandes ou placa de vídeo: pode não caber ou ficar lento na tela de 3,5\".",
  "@desktop": "O raspOS já é o ambiente deste aparelho. Este fica instalado, mas não abre sozinho.",
  "@pesado": "Pesado para 1 GB de memória: pode deixar o aparelho lento.",
  "@hotspot": "Usa o Wi-Fi do aparelho: a conexão atual cai. Tenha um cabo de rede ligado.",
  "@terminal": "Pode precisar de ajustes pelo Terminal depois de instalar.",
};
const pega = async u => { const r = await fetch(u); if (!r.ok) throw new Error(`${r.status} ${u}`); return r };
const docs = {}, falhas = [], semSecao = [];
const chave = t => t.normalize("NFD").toLowerCase().replace(/[^a-z0-9]/g, "");
async function acesso(nome, link) {  // endereço web, usuário e senha da seção do app na documentação do DietPi
  const m = /software\/(\w+)\/#(.+)$/.exec(link || ""); if (!m) return {};
  docs[m[1]] ??= pega(`https://raw.githubusercontent.com/MichaIng/DietPi-Docs/master/docs/software/${m[1]}.md`).then(r => r.text(), () => "");
  const secoes = (await docs[m[1]]).split(/^## /m).slice(1).map(s => [chave(s.split("\n")[0].replace(/\{.*\}/, "")), s]);
  const s = (secoes.find(x => x[0] === chave(nome)) ?? secoes.find(x => x[0] === chave(m[2])) ?? secoes.find(x => x[0].startsWith(chave(nome))))?.[1];
  if (!s) { if (!/^(desktop|programming)$/.test(m[1])) semSecao.push(nome); return {} }
  const url = /https?:\/\/<your\.IP>[^\s`>")]*/.exec(s)?.[0].replace("<your.IP>", "{ip}");
  if (!url || nome === "Mumble Server") return {};  // a porta do Mumble não é uma página
  const campo = r => r.exec(s)?.[1].trim(), usuario = campo(/^\W*(?:Default )?User(?:name)?s?\W*[:=]\s*`([^`<]+)`/mi), senha = campo(/^\W*(?:Default )?Password\W*[:=]\s*`([^`]+)`/mi);
  return { url, usuario, senha: senha && (/global/i.test(senha) ? "*" : /</.test(senha) ? undefined : senha) };  // * = senha global
}
const si = Object.fromEntries((await (await pega("https://cdn.jsdelivr.net/npm/simple-icons@13.21.0/_data/simple-icons.json")).json()).icons.map(i => [(i.slug ?? i.title.toLowerCase().replace(/[^a-z0-9]/g, "")), i.hex]));
const lista = Object.fromEntries(fs.readFileSync(process.argv[2], "utf8").trim().split("\n").map(l => l.split("|")).map(c => [c[0].split(" ")[0], c]));
fs.rmSync(saida, { recursive: true, force: true }); fs.mkdirSync(saida + "/icones", { recursive: true });
const cat = {}, tmp = fs.mkdtempSync(os.tmpdir() + "/loja");
for (const l of fs.readFileSync(aqui + "/apps.txt", "utf8").split("\n")) {
  if (!l || l[0] === "#") continue;
  const [id, icone, desc, aviso, req] = l.split("|"), a = cat[id] = { d: desc };
  if (req) { const m = /^ram=(\d+)$/.exec(req); if (!m) throw new Error(`${id}: ${req}`); a.ram = +m[1] }
  if (aviso) { a.aviso = AVISOS[aviso] ?? aviso; if (aviso[0] === "@" && !AVISOS[aviso]) throw new Error(aviso) }
  Object.assign(a, await acesso(lista[id]?.[2] ?? id, lista[id]?.[5]));
  if (!icone || icone === "si:") continue;
  const arq = icone.replace(":", "-") + (icone.startsWith("si:") ? ".svg" : ".png"), dst = `${saida}/icones/${arq}`;
  try {
    if (!fs.existsSync(dst)) {
      if (icone.startsWith("si:")) {
        const n = icone.slice(3), s = await (await pega(`https://cdn.jsdelivr.net/npm/simple-icons@13.21.0/icons/${n}.svg`)).text();
        fs.writeFileSync(dst, s.replace("<svg ", `<svg fill="#${si[n] ?? "333333"}" `));
      } else {
        fs.writeFileSync(tmp + "/a.png", Buffer.from(await (await pega(`https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/${icone}.png`)).arrayBuffer()));
        execFileSync("ffmpeg", ["-loglevel", "error", "-y", "-i", tmp + "/a.png", "-vf", "scale=64:64:force_original_aspect_ratio=decrease:flags=lanczos,format=rgba,pad=64:64:(ow-iw)/2:(oh-ih)/2:color=0x00000000", "-frames:v", "1", dst]);
      }
    }
    a.icone = arq;
  } catch (e) { falhas.push(`${id}: ${e.message}`) }
}
fs.rmSync(tmp, { recursive: true });
fs.writeFileSync(saida + "/catalogo.json", "{\n" + Object.entries(cat).map(([k, v]) => JSON.stringify(k) + ":" + JSON.stringify(v)).join(",\n") + "\n}\n");
console.log(Object.keys(cat).length, "apps,", Object.values(cat).filter(a => a.icone).length, "com ícone,", Object.values(cat).filter(a => a.url).length, "com endereço web");
console.log("sem descrição:", Object.keys(lista).filter(i => !cat[i]).join(" ") || "nenhum", "| sobrando:", Object.keys(cat).filter(i => !lista[i]).join(" ") || "nenhum"); console.log("sem seção na documentação:", semSecao.join(", ")); console.log(falhas.join("\n"));
