import unicodedata
import webbrowser
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote

import streamlit as st

from nfse.adn import AdnClient
from nfse.cache import Cache
from nfse.certificado import CertificadoInvalido, carregar_certificado, dias_para_vencer, vencido
from nfse.config import (dados_dir, escolher_pasta, ler_config, mes_anterior, meses_entre,
                         salvar_config, selecionar_mes)
from nfse.formato import fmt_doc, separar_cnpjs
from nfse.lote import executar_lote

st.set_page_config(page_title="Coletor NFS-e", page_icon=":material/receipt_long:",
                   layout="wide")
DADOS = dados_dir()
DADOS.mkdir(parents=True, exist_ok=True)
cache = Cache(DADOS / "cache.sqlite")
MARCADAS = "__marcadas__"  # marcador de "remover as empresas marcadas"
LISTA_ALTURA = 150  # px do campo de empresas; as etiquetas rolam por dentro, a página não cresce
LISTA_OCUPADA = 130  # durante o download a lista encolhe e o andamento ocupa o espaço que sobra
WHATSAPP = "https://wa.me/5582998017293?text=" + quote("Olá! Vim pelo programa Coletor NFS-e.")
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
modo = st.session_state.get("rodando", False)  # True = lote; "relatorio"; "pendentes"
ocupado = bool(modo)  # qualquer download em andamento trava a tela

# Identidade do Ajustador SPED: títulos em Bahnschrift, valores em Consolas, âmbar de destaque.
st.html("""<style>
.topo{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 14px;margin:0}
.topo h1{font-family:Bahnschrift,'Segoe UI',sans-serif;font-weight:600;font-size:28px;
  letter-spacing:.2px;margin:0;padding:0;color:#E7EBF3}
.topo .reg{font-family:Consolas,monospace;font-size:14px;color:#8B96AB}
.topo .sub{color:#56627A;font-size:11px;margin-left:auto}
.resumo{display:flex;flex-wrap:wrap;align-items:center;gap:8px;color:#8B96AB;font-size:14px}
.resumo .chip{font-family:Consolas,monospace;font-size:14px;background:#F2B544;color:#1A1406;
  padding:2px 8px;border-radius:4px}
.resumo .seta{color:#8B96AB}
[class*="st-key-card_"]{background:#212B3B;padding:.9rem 1.1rem 1rem}
[class*="st-key-card_"] h3{padding:.1rem 0 .2rem}
.st-key-calendario button{min-height:2.1rem;padding:.15rem 0}
.st-key-whatsapp{display:flex;justify-content:flex-end}
.st-key-whatsapp button{color:#56627A;min-height:1.6rem;padding:.1rem .4rem}
.st-key-whatsapp button p{font-size:12px}
.st-key-whatsapp button:hover{color:#F2B544;background:transparent}
.st-key-card_certificado{padding:.6rem 1.1rem .8rem}
.st-key-card_certificado h3{font-size:1rem;font-weight:600;color:#8B96AB}
.st-key-card_certificado [data-testid="stFileUploaderDropzone"]{min-height:0;padding:0 .6rem;
  background:transparent;border:1px dashed #3A475C;align-items:center}
.st-key-card_certificado [data-testid="stFileUploaderDropzoneInstructions"]{display:none}
.st-key-card_certificado [data-testid="stFileUploaderDropzone"] button{border:0;background:transparent;color:#E7EBF3}
.st-key-card_certificado [data-testid="stFileUploaderDropzone"]:hover{border-color:#F2B544}
.st-key-baixar button{height:3.1rem;font-family:Bahnschrift,'Segoe UI',sans-serif;
  font-size:17px;color:#1A1406}
.st-key-baixar button:disabled{background:#2E3A4F;color:#8B96AB;border-color:#2E3A4F}
.st-key-baixar button p{font-size:17px}
</style>""")

# O Streamlit não traduz os textos internos dos seus componentes (envio de arquivo, lista suspensa).
# Este script troca, na tela, os que aparecem em inglês pelos equivalentes em português.
st.html(r"""<script>
(() => {
  if (window.__traduzido) return;
  window.__traduzido = true;
  const T = {
    "Upload": "Escolher arquivo", "Browse files": "Procurar arquivos",
    "Drag and drop file here": "Arraste o arquivo aqui", "Select all": "Selecionar todas",
    "No results": "Sem resultados", "Skip to main content": "Ir para o conteúdo principal",
    "Press Enter to apply": "Enter para aplicar", "Press Ctrl+Enter to apply": "Ctrl+Enter para aplicar",
    "Remove": "Remover", "Running...": "Executando...", "Clear all": "Limpar tudo", "Clear value": "Limpar", "Close": "Fechar",
  };
  const limite = /^(?:Limit )?(\d+)\s?MB per file$/;  // o ' • PFX, P12' vem em outro nó
  const trocar = (t) => {
    const k = t.trim();
    if (T[k]) return t.replace(k, T[k]);
    const m = k.match(limite);
    return m ? t.replace(k, `Até ${m[1]} MB por arquivo`) : t;
  };
  const passar = (raiz) => {
    const it = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    for (let n = it.nextNode(); n; n = it.nextNode()) {
      if (/^(SCRIPT|STYLE)$/.test(n.parentElement.tagName)) continue;
      const novo = trocar(n.nodeValue);
      if (novo !== n.nodeValue) n.nodeValue = novo;
    }
    if (raiz.querySelectorAll) raiz.querySelectorAll("[aria-label],[title],[placeholder]").forEach((e) => {
      for (const a of ["aria-label", "title", "placeholder"]) {
        const v = e.getAttribute(a);
        if (v && T[v.trim()]) e.setAttribute(a, T[v.trim()]);
      }
    });
  };
  new MutationObserver(() => passar(document.body))
    .observe(document.body, {childList: true, subtree: true, characterData: true});
  passar(document.body);
})();
</script>""", unsafe_allow_javascript=True)


def ordenar_empresas(empresas):
    """Ordem alfabética pela razão social (sem acento/caixa); sem razão vão para o fim, por CNPJ."""
    def chave(e):
        cnpj, razao = e
        nome = unicodedata.normalize("NFD", razao or "").encode("ascii", "ignore").decode().lower()
        return (razao is None, nome, cnpj)
    return sorted(empresas, key=chave)


def marcar_todas():
    st.session_state.sel_empresas = [c for c, _ in cache.listar_empresas()]


def desmarcar_todas():
    st.session_state.sel_empresas = []


def adicionar():
    antes = len(cache.listar_empresas())
    invalidos = []
    for c in separar_cnpjs(st.session_state.novo_cnpj):
        try:
            cache.adicionar_empresa(c)
        except ValueError:
            invalidos.append(c)
    novas = len(cache.listar_empresas()) - antes
    if novas:
        st.session_state.ok_cnpj = f"{novas} empresa(s) adicionada(s)."
    if invalidos:
        st.session_state.erro_cnpj = "CNPJ inválido: " + ", ".join(invalidos)
    st.session_state.novo_cnpj = "\n".join(invalidos)  # deixa só os inválidos para corrigir


def confirmar(texto, rotulo, acao):
    st.warning(texto, icon=":material/delete_forever:")
    s, n = st.columns(2)
    if s.button(rotulo, type="primary", width="stretch", disabled=ocupado):
        acao()
        del st.session_state.remover
        st.rerun()
    if n.button("Cancelar", width="stretch", disabled=ocupado):
        del st.session_state.remover
        st.rerun()


topo, contato = st.columns([6, 1.3], vertical_alignment="center")
topo.html('<div class="topo"><h1>Coletor NFS-e</h1><span class="reg">Padrão Nacional / ADN</span>'
          '<span class="sub">Desenvolvido por Romany Melo</span></div>')
contato.button("Falar no WhatsApp", type="tertiary", icon=":material/chat:", key="whatsapp",
               on_click=lambda: webbrowser.open(WHATSAPP))  # abre no navegador do usuário

# Tudo visível sem rolar: empresas à esquerda; certificado, opções e ação à direita.
esq, dir = st.columns([1, 1.2], gap="medium")

# Empresas
empresas = ordenar_empresas(cache.listar_empresas())
nomes = {c: f"{r or 'razão social aparece após o 1º download'}  ·  {fmt_doc(c)}" for c, r in empresas}
st.session_state.sel_empresas = [c for c in st.session_state.get("sel_empresas", []) if c in nomes]
marcadas = len(st.session_state.sel_empresas)
with esq, st.container(border=True, gap="small", key="card_empresas"):
    cab = st.container(horizontal=True, vertical_alignment="bottom")
    cab.subheader("Empresas")
    if empresas:
        cab.caption(f"{marcadas} de {len(empresas)} marcadas", width="content")
    c1, c2 = st.columns([2.4, 1], vertical_alignment="bottom")
    c1.text_area("CNPJs", key="novo_cnpj", height=80, disabled=ocupado,
                 placeholder="Cole um ou vários CNPJs, um por linha")
    c2.button("Adicionar", on_click=adicionar, width="stretch", disabled=ocupado,
              icon=":material/add:")
    if ok := st.session_state.pop("ok_cnpj", None):
        st.success(ok, icon=":material/check_circle:")
    if erro := st.session_state.pop("erro_cnpj", None):
        st.error(erro, icon=":material/error:")
    lista = st.container(height=LISTA_OCUPADA if ocupado else LISTA_ALTURA,
                         border=False)  # rola por dentro, não a página
    if not empresas:
        lista.caption("Nenhuma empresa ainda. Cole os CNPJs acima e clique em Adicionar.")
    if empresas:
        lista.multiselect("Empresas para baixar", [c for c, _ in empresas], key="sel_empresas",
                          format_func=nomes.get, placeholder="Escolha as empresas (digite para filtrar)",
                          disabled=ocupado)
    if empresas:
        acoes = st.container(horizontal=True)
        acoes.button("Marcar todas", on_click=marcar_todas, type="tertiary",
                     icon=":material/done_all:", disabled=ocupado)
        acoes.button("Desmarcar todas", on_click=desmarcar_todas, type="tertiary",
                     icon=":material/remove_done:", disabled=ocupado)
        if acoes.button("Remover marcadas", type="tertiary", icon=":material/delete:",
                        disabled=ocupado or not marcadas):
            st.session_state.remover = MARCADAS
    painel = st.container() if ocupado else None  # andamento do download, no lugar da lista
    rem = st.session_state.get("remover")
    if rem == MARCADAS and marcadas:
        def remover():
            for c in st.session_state.sel_empresas:
                cache.remover_empresa(c)
            st.session_state.pop("sel_empresas", None)
        confirmar(f"Remover {marcadas} empresa(s) marcada(s)? O histórico baixado delas será "
                  "apagado. Os arquivos já salvos na pasta de saída ficam.",
                  "Confirmar remoção", remover)
selecionadas = [c for c, _ in empresas if c in st.session_state.get("sel_empresas", [])]

# Certificado (só em memória)
cert = None
cert_vencido = False
with dir, st.container(border=True, gap="small", key="card_certificado"):
    st.subheader("Certificado Digital")
    k1, k2 = st.columns([3, 2], vertical_alignment="top")
    arq = k1.file_uploader("Arquivo .pfx ou .p12", type=["pfx", "p12"], disabled=ocupado)
    senha = k2.text_input("Senha", type="password", disabled=ocupado,
                          help="Usada só enquanto o programa está aberto. Nada é salvo.")
    if arq and senha:
        try:
            cert = carregar_certificado(arq.getvalue(), senha)
            dias = dias_para_vencer(cert, datetime.now(timezone.utc))
            cert_vencido = vencido(cert, datetime.now(timezone.utc))
            nome, _, doc = cert.titular.partition(":")
            k2.markdown(f":green[:material/verified:] **{nome}**  \n"
                        + (f"`{fmt_doc(doc)}`  " if doc else "")
                        + f":gray[válido até {cert.validade:%d/%m/%Y}]")
            if dias < 30:
                st.warning(f"O certificado vence em {dias} dia(s)." if dias >= 0
                           else "O certificado está vencido.", icon=":material/warning:")
        except CertificadoInvalido as e:
            st.error(str(e), icon=":material/error:")

# O que baixar
if "pasta_base" not in st.session_state:
    # padrão: "saida" ao lado de "dados" (no .exe, ao lado do executável)
    st.session_state.pasta_base = ler_config().get("pasta_base") or str(DADOS.parent / "saida")


def procurar_pasta():
    if escolhida := escolher_pasta(st.session_state.pasta_base):
        st.session_state.pasta_base = escolhida


def mes_fmt(m):
    return f"{m[5:]}/{m[:4]}"


hoje = date.today()
hoje_mes = f"{hoje.year}-{hoje.month:02d}"
if "mes_ini" not in st.session_state:  # padrão: o mês anterior, que é o que se baixa no dia a dia
    st.session_state.mes_ini = st.session_state.mes_fim = mes_anterior(hoje)
    st.session_state.cal_ano = int(mes_anterior(hoje)[:4])
    st.session_state.cal_esperando_fim = False


def clicar_mes(m):
    s = st.session_state
    s.mes_ini, s.mes_fim, s.cal_esperando_fim = selecionar_mes(
        s.mes_ini, s.mes_fim, s.cal_esperando_fim, m)


def mudar_ano(delta):
    st.session_state.cal_ano += delta


with dir, st.container(border=True, gap="small", key="card_opcoes"):
    st.subheader("O que baixar")
    cal, outras = st.columns([1.05, 1], gap="medium")
    with cal:  # calendário de meses: 1 clique = um mês; 2 cliques = um período
        ano = st.session_state.cal_ano
        topo = st.container(horizontal=True, vertical_alignment="center")
        topo.caption("Competência", width="stretch")
        topo.button("", key="ano_menos", icon=":material/chevron_left:", type="tertiary",
                    on_click=mudar_ano, args=(-1,), disabled=ocupado or ano <= hoje.year - 5)
        topo.markdown(f"**{ano}**")
        topo.button("", key="ano_mais", icon=":material/chevron_right:", type="tertiary",
                    on_click=mudar_ano, args=(1,), disabled=ocupado or ano >= hoje.year)
        with st.grid(4, wrap=False, min_column_width=40, gap="small", key="calendario"):
            for i, nome in enumerate(MESES, start=1):
                m = f"{ano}-{i:02d}"
                dentro = st.session_state.mes_ini <= m <= st.session_state.mes_fim
                st.button(nome, key=f"mes_{m}", on_click=clicar_mes, args=(m,), width="stretch",
                          type="primary" if dentro else "secondary", disabled=ocupado or m > hoje_mes)
        st.caption("Agora clique no mês final." if st.session_state.cal_esperando_fim
                   else "Clique num mês, ou em dois meses para um período.")
    ini, fim = st.session_state.mes_ini, st.session_state.mes_fim
    with outras:
        papeis = st.pills("Notas", ["PRESTADOR", "TOMADOR"], selection_mode="multi",
                          default=["PRESTADOR", "TOMADOR"], disabled=ocupado,
                          help="Emitidas: a empresa é a prestadora. Recebidas: a empresa é a tomadora.",
                          format_func=lambda p: "Emitidas" if p == "PRESTADOR" else "Recebidas")
        formatos = st.pills("Arquivos", ["XML", "PDF"], selection_mode="multi",
                            default=["XML", "PDF"], disabled=ocupado)
        base = st.text_input("Pasta de saída", key="pasta_base", disabled=ocupado,
                             help="Digite ou cole o caminho, ou clique em Escolher pasta.")
        st.button("Escolher pasta…", on_click=procurar_pasta, width="stretch", disabled=ocupado,
                  icon=":material/folder_open:")

problemas = []
if cert_vencido:
    problemas.append("O certificado está vencido.")
if not cert:
    problemas.append("Selecione o certificado e digite a senha.")
if not selecionadas:
    problemas.append("Marque ao menos uma empresa.")
if ini > fim:
    problemas.append("O mês inicial é maior que o mês final.")
if not base.strip():
    problemas.append("Informe a pasta de saída.")
elif not Path(base.strip()).is_absolute():  # relativa cairia numa pasta temporária do .exe
    problemas.append("Informe o caminho completo da pasta de saída (ex.: C:\\Clientes\\NFSe).")
if not papeis:
    problemas.append("Escolha emitidas, recebidas ou as duas.")
sem_formato = not formatos  # "Baixar só o relatório" não precisa de formato


def preparar_painel(cnpjs, primeira_vez=False):
    """Andamento dentro do cartão de empresas (no lugar da lista), para a página não crescer."""
    with painel:
        st.caption(":material/front_hand: Não mexa na tela até terminar."
                   + ("  \nPrimeira vez: o histórico inteiro será baixado e pode demorar."
                      if primeira_vez else ""))
        barra = st.progress(0.0)
        caixa = st.container(height=100, border=False)
        areas = {c: caixa.empty() for c in cnpjs}
    prontas = set()

    def progresso(cnpj, msg):
        areas[cnpj].markdown(f"`{fmt_doc(cnpj)}`  {msg}")
        if msg == "Concluído" or msg.startswith("Erro"):
            prontas.add(cnpj)
            barra.progress(len(prontas) / len(cnpjs))

    return progresso


def cliente_adn():
    """Cria o cliente do ADN; certificado com cadeia vencida etc. vira mensagem, não traceback."""
    try:
        return AdnClient(cert)
    except Exception as exc:
        st.session_state["rodando"] = False
        st.error(f"Não foi possível usar o certificado ({type(exc).__name__}). Confira o arquivo, "
                 "a senha e a validade.", icon=":material/error:")
        st.stop()


def rodar(cnpjs, xml, pdf, so_relatorio=False):
    salvar_config({"pasta_base": base})
    progresso = preparar_painel(cnpjs, any(cache.ult_nsu(c) == 0 for c in cnpjs))
    meses = meses_entre(ini, fim)
    res = executar_lote(cliente_adn(), cache, cnpjs, meses, Path(base),
                        xml, pdf, set(papeis), progresso, so_relatorio)
    st.session_state.resultados = res
    st.session_state.params = dict(meses=meses, base=base, papeis=set(papeis))
    st.session_state.abrir_resultado = True


with dir:
    # Resumo do pedido: o que vai ser baixado, nas fichas âmbar
    if problemas:
        st.caption(":material/radio_button_unchecked: " + "  ".join(problemas))
    else:
        periodo = mes_fmt(ini) if ini == fim else f"{mes_fmt(ini)} a {mes_fmt(fim)}"
        notas = " + ".join("Emitidas" if p == "PRESTADOR" else "Recebidas" for p in papeis)
        fichas = [f"{len(selecionadas)} empresa{'s' if len(selecionadas) > 1 else ''}", periodo,
                  notas]
        if formatos:
            fichas.append(" + ".join(formatos))
        st.html('<div class="resumo">'
                + "".join(f'<span class="chip">{escape(f)}</span>' for f in fichas) + "</div>")
        if sem_formato:
            st.caption("Nenhum arquivo marcado: só o relatório pode ser baixado.")
    tem_resultado = bool(st.session_state.get("resultados"))
    cols = st.columns([1.6, 1, 0.3] if tem_resultado else [1.7, 1], vertical_alignment="center")
    if cols[0].button("Baixar notas", key="baixar", type="primary", width="stretch",
                      disabled=ocupado or bool(problemas) or sem_formato):
        st.session_state["rodando"] = True
        st.rerun()  # reexecuta com os widgets desabilitados e então roda o lote
    if cols[1].button("Baixar só o relatório", icon=":material/summarize:", width="stretch",
                      disabled=ocupado or bool(problemas),
                      help="Atualiza as notas e salva só os relatórios, direto na pasta de saída "
                           "(ex.: 'EMPRESA - CNPJ - 10.2026 - RELATORIO PRESTADOR.pdf'), sem "
                           "subpastas, XML ou PDF das notas."):
        st.session_state["rodando"] = "relatorio"
        st.rerun()
    if tem_resultado and cols[2].button("", key="ver_resultado", icon=":material/table_view:",
                                        help="Ver o resultado do último download", disabled=ocupado):
        st.session_state.abrir_resultado = True

if modo in (True, "relatorio"):
    try:
        so_rel = modo == "relatorio"
        rodar(selecionadas, not so_rel and "XML" in formatos, not so_rel and "PDF" in formatos,
              so_rel)
    finally:
        st.session_state["rodando"] = False
    st.rerun()

if modo == "pendentes":
    res = st.session_state.get("resultados") or []
    try:
        p = st.session_state.params
        cadastradas = {c for c, _ in empresas}
        pend = [r.cnpj for r in res if r.falhas_pdf and r.cnpj in cadastradas]
        novos = executar_lote(cliente_adn(), cache, pend, p["meses"], Path(p["base"]), False,
                              True, p["papeis"], preparar_painel(pend))
        por = {r.cnpj: r for r in novos}
        for r in res:
            if r.cnpj in por:  # mantém contagens do 1º download; atualiza falhas/erro
                r.falhas_pdf = por[r.cnpj].falhas_pdf
                r.pdf_gerados = por[r.cnpj].pdf_gerados
                r.erro = por[r.cnpj].erro or r.erro
    finally:
        st.session_state["rodando"] = False
    st.session_state.abrir_resultado = True
    st.rerun()


@st.dialog("Resultado do download", width="large")
def mostrar_resultado():
    """O resultado abre numa janela por cima da tela, em vez de crescer a página."""
    res = st.session_state.get("resultados") or []
    st.dataframe(
        [{"Empresa": f"{fmt_doc(r.cnpj)}  {r.razao or ''}", "Emitidas": r.prestador,
          "Recebidas": r.tomador, "PDFs oficiais pendentes": len(r.falhas_pdf),
          "PDFs gerados (não oficiais)": r.pdf_gerados, "Notas ilegíveis": r.ilegiveis,
          "Erro": r.erro or ""} for r in res],
        hide_index=True, alt="Resultado por empresa")
    if any(r.falhas_pdf for r in res) and cert and not ocupado:
        st.info("Alguns DANFSe oficiais não vieram (o serviço do governo costuma ficar fora do "
                "ar). Uma versão não oficial foi gerada a partir do XML, na pasta "
                "'PDF (gerado - não oficial)'.", icon=":material/info:")
        if st.button("Baixar PDFs pendentes", icon=":material/refresh:"):
            st.session_state["rodando"] = "pendentes"
            st.rerun()  # reexecuta com a tela travada e então baixa os PDFs


# Abre uma vez (ao terminar o download, ou ao clicar em "ver resultado"), não a cada interação
if st.session_state.pop("abrir_resultado", False) and st.session_state.get("resultados"):
    mostrar_resultado()
