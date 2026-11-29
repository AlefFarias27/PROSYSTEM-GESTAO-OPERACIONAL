# Frontend — convenções do ProSystem · Gestão Operacional

Leia antes de escrever qualquer tela. Vale para os módulos (`src/modules/gestao`, `src/modules/acesso`) e para
tudo que vier depois. Convenções herdadas do ProSystem · Contabilidade (mesma casca e vocabulário visual).

## Stack e restrições do compilador

- React 19 + TypeScript 6 (`strict`, `noUnusedLocals`, `noUnusedParameters`,
  `verbatimModuleSyntax` → use `import type`, `erasableSyntaxOnly` → **sem `enum`**, sem
  parâmetros de construtor com modificador). Vite 8. react-router-dom v7. axios.
- Validação: `npm run build` (= `tsc -b && vite build`) e `npm run lint` têm de passar.
- Bibliotecas aprovadas neste projeto: `lucide-react` (ícones). Não adicione outras (o
  `pptxgenjs` saiu com a Apresentação da DRE em out/2026). (O `xlsx` saiu junto com a importação de planilha do
  Tributário, que hoje lê as views do Focco.)

## Proibições (docs/AGENT.md)

- `innerHTML`, `dangerouslySetInnerHTML`, `eval`, `new Function()` — **zero tolerância**.
  O legado montava HTML por string e avaliava fórmulas com `Function()`; aqui tudo é JSX e a
  fórmula `L1+L2-L3` passa por um avaliador aritmético próprio (tokens: números, `L\d+`,
  `+ - * /`, parênteses).
- Cor hex no código ou no CSS do módulo. Só `var(--token)` de `src/styles/tokens.css` ou
  transparências deles (`rgba(...)`).
- Tocar em `src/components/casca/**`, `src/styles/casca.css`, `src/styles/tokens.css`
  (regra 1 do kit) ou renomear as classes da casca.
- URL de API absoluta: `src/services/api.ts` já é relativo (`/api/...`) e `withCredentials`.

## Onde cada coisa mora

```
src/
├── components/casca/      a casca (kit) — não editar
├── components/layout/     Layout.tsx: menu, títulos, slots (acoes, barraExtra)
├── components/ui/         ToastProvider/useToast, Modal (prop `classe` p/ largura própria), MultiSelect, Sparkline, CampoData
├── context/               AuthContext (sessão) · AcessoContext (useAcesso().pode(tela, nível), usePodeEditar())
├── utils/formato.ts       money, compact, pct, inteiro, parseNumero, canon, semAcento,
│                          periodoOrd, ordenarPeriodos, labelPeriodo, dataBr, cmpPt, baixarArquivo
│                          (formatação comum: o módulo reexporta ou embrulha, não duplica)
├── services/api.ts        axios da app
├── styles/ui.css          vocabulário de conteúdo (classes abaixo)
└── modules/<m>/
    ├── index.tsx          exportações do CONTRATO com Layout/App (nomes fixos — ver o stub)
    ├── core/              lógica pura em TS, sem React (regras, motores, normalização)
    ├── components/        componentes do módulo
    ├── pages/             uma página por rota
    ├── services/          chamadas à API do módulo (se houver)
    └── <m>.css            estilos que só este módulo usa (importado pelo index.tsx)
```

Cada módulo é dono EXCLUSIVO da sua pasta. Fora dela, só os pontos de contato já
declarados em `index.tsx`. Precisa de um componente genérico novo? Crie dentro do módulo.

### Utilitários (nov/2026)

No menu, o grupo «Utilitários» tem **um item por módulo** (aqui, só Gestão Operacional); cada utilitário é
uma **aba** dentro dele (`components/layout/AbasUtilitario.tsx`, faixa `.util-abas` sob a barra do topo):
Cadastros e Calendário. O catálogo é `components/layout/utilitarios.ts`: endereço `/utilitarios/<módulo>/<aba>`
e a tela da Central de Acesso. Utilitário novo: uma aba nesse catálogo + a rota em `routes.tsx` + a tela em
`TELAS` (`acesso_telas.py`, nome «Módulo › Aba»). O item do módulo aparece se a pessoa vê ao menos uma aba e
abre na primeira que ela vê; com uma aba só, a faixa de abas não aparece.

## Estado

Estado que precisa sobreviver à troca de tela (base importada, filtros, cadastro, análise)
vive no provider do módulo (`<m>Provider`, montado em `App.tsx`). Estado local de tela
fica no `useState` da página. Sem store externo.

## Vocabulário visual (ui.css) — use estas classes, não invente outras parecidas

| Para | Classe(s) |
|---|---|
| Cartão | `.card` (+ `.flat`, `.tight`), cabeçalho `.card-h` com `h2` e `.sub`; `.card-h .tools` para botões à direita; `.foot-note` para a nota no pé |
| Indicadores | `.kpis > .kpi` com `.k-l` (rótulo), `.k-v` (valor, mono; `.pos`/`.neg`), `.k-s` (apoio); `.kpi.dark` para o principal |
| Botões | `.btn` (+ `.primary` azul, `.ink` tinta, `.gold`, `.ghost`, `.danger`, `.on`, `.small`, `.icon`, `.full`) |
| Campos | `.field > label + .input|.select|textarea`; grade `.fields` (+ `.wide`); checkbox `.check` (+ `.boxed`) |
| Segmentado / abas | `.seg > button.on`; `.tabs > button.on` |
| Pastilhas | `.chips > .chip.on`; `.tag` (+ `.ok`, `.warn`, `.err`) |
| Seleção múltipla | componente `MultiSelect` de `components/ui` (lista suspensa com ações, busca opcional) |
| Tabela | `.twrap` (+ `.tall`) `> table.t`; `th.num/td.num` para números; `td.first/th.first` coluna fixa; `tr.total`, `tr.grand`, `tfoot`; cores de valor `td.cell-pos` / `td.cell-neg` |
| Hierarquia em tabela | linhas `tr.dark0` / `tr.dark1` (tinta + barra dourada, para Seção/Tipo), `tr.lvl1..lvl4` (níveis contábeis claros), `tr.formula` (subtotal/fórmula); célula `.tree-node` com `button.tree-toggle` (ou `.tree-spacer`) e `.tree-label`; `tr.hidden-row` esconde |
| Barras horizontais | `.bars > .bar` com `.bn`, `.track > .fill(.gold|.neg)`, `.bv`; totais `.totals` |
| Faixa de filtros (slot `barraExtra`) | `.filters` com `.field`(+`.narrow`), `.sep`, `.spacer` |
| Avisos | `.notice` (+ `.warn`, `.err`, `.ok`); vazio `.empty`; linha de status `.status(.ok|.err)` |
| Carregamento | `.spinner`; `.progress > i` (style width %) |
| Modal | componente `Modal` de `components/ui` |
| Data ou mês que grava ou relê dados ao mudar | componente `CampoData` de `components/ui` (`tipo="date"|"month"`): só avisa com o valor completo e ano plausível, depois de uma pausa na digitação ou ao sair do campo. O `<input type="date">` comum dispara a cada tecla (o ano passa por 0002, 0020…) e travava telas que gravam na hora; nele, só formulário que grava no botão |
| Toast | `useToast().toast(texto, 'ok'|'err'|'info')` |
| Tendência | componente `Sparkline`; célula `td.spark-cell`; legenda do mapa de calor `.heat-legend` com `.heat-dot.red/.green` |
| Layout | `.row` (+ `.spread`, `.end`, `.top`), `.stack`, `.grid.two/.three`, `.grow`, `.section-gap` |

Mapa de calor em célula: `style={{ background: 'rgba(31,122,92,.35)' }}` (melhora, verde
`--down`) ou `rgba(192,68,46,.35)` (piora, vermelho `--up`), com `title` explicando.

Na barra do topo (slot `acoes` do Layout): use `span.tchip` para pastilhas informativas
(mono, translúcidas) e `button.fbtn` para botões — são classes da casca, feitas para o
fundo escuro do topo. Nada de `.btn` lá dentro.

## Texto e números

- Tudo em português (rótulos, dicas, mensagens de erro). Sem emoji e sem glifos de
  texto como ícone: ícones são `lucide-react`, 14–16 px, `strokeWidth` 1.75 em botões.
- Dinheiro com `money()`; grandes valores em KPI/barras com `compact()`; percentuais
  com `pct()`. Números SEMPRE em célula `.num` (mono, tabular).
- Valor negativo em vermelho (`.cell-neg` / `.neg`), positivo em verde só onde o sinal
  é uma informação (KPI de créditos/débitos); na DRE o positivo é tinta e só o negativo
  é vermelho, célula a célula (regra do legado v5).

## Acessibilidade mínima

Botões de ícone com `title` e `aria-label`; tabelas com `thead`; controles com `label`.

## Testes

Um arquivo de teste por motor em `core/` é bem-vindo, mas o projeto ainda não tem runner
configurado — não adicione dependência de teste; valide os motores com `tsc` e com os
cenários descritos no README do módulo (`src/modules/<m>/README.md`), que você escreve.

## Ferramentas de todas as telas (out/2026)

`components/layout/FerramentasTela.tsx`, no slot de ações do topo, depois das ações do módulo:
«Esconder/Mostrar filtros» (some com todo elemento de classe `filtros-tela`; aparece só quando a
tela tem um; a escolha fica no `localStorage`) e «Tela cheia» (a área `.main` sem o menu, por
`hooks/useTelaCheia.ts`, com recurso por CSS quando o navegador nega a Fullscreen API). Bloco de
filtro novo numa tela: acrescente a classe `filtros-tela`. Não crie botão de tela cheia local.
