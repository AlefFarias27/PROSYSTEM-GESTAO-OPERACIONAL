# Design System Base — Cores e Tokens Essenciais

> Documento mínimo para garantir consistência visual entre projetos.  
> **Stack obrigatória:** React + TypeScript, CSS puro (sem Tailwind/CSS-in-JS), Lucide React, Google Fonts.

---

## 1. Paleta de Cores Principal

Use **apenas as variáveis CSS** abaixo – nunca cores hex hardcoded.

| Token | Hex | Uso típico |
|-------|-----|-------------|
| `--color-navy-900` | `#0b1d3a` | Fundos escuros (sidebar, headers), texto principal |
| `--color-navy-800` | `#14345f` | Hover de navy, topbar, gradientes |
| `--color-blue-600` | `#2f6fae` | Acentos primários (links ativos, foco, ícones) |
| `--color-gold-500` | `#dda32a` | Acentos secundários (indicadores, detalhes) |
| `--color-bg` | `#ecf5fc` | Fundo geral da página |
| `--color-card` | `#ffffff` | Fundo de cards |
| `--color-surface` | `#f6fafd` | Superfícies secundárias (linhas de lista) |
| `--color-border` | `#d7e9f8` | Bordas de cards e containers |
| `--color-text` | `#0b1d3a` | Texto principal |
| `--color-muted` | `#5a7a9a` | Texto secundário, labels |

### Cores semânticas (estados)

| Token | Hex | Uso |
|-------|-----|-----|
| `--color-success` | `#15803d` | Texto positivo, sucesso |
| `--color-success-bg` | `#dcfce7` | Fundo de badge de sucesso |
| `--color-danger` | `#dc2626` | Texto de erro, negativo |
| `--color-danger-bg` | `#fee2e2` | Fundo de badge de erro |
| `--color-warning` | `#a16207` | Texto de alerta |
| `--color-warning-bg` | `#fef9c3` | Fundo de badge de alerta |
| `--color-purple` | `#7c3aed` | Acento terciário |

---

## 2. Tokens de Design

### 2.1 Fontes (Google Fonts)

```css
@import url("https://fonts.googleapis.com/css2?family=Sora:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap");

:root {
  --font-main: "Sora", ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}