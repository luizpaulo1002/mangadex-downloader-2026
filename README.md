# mangadex-dowloader-2026

Downloader moderno e assíncrono para MangaDex (API v5), inspirado no `mansuf/mangadex-downloader`, construído com `httpx`, `typer`, `rich` e `pydantic`.

> **Languages / Idiomas / 言語:** [Português](#-português) · [English](#-english) · [日本語](#-日本語)

---

## 🇧🇷 Português

### Recursos

- **Async & Concorrente**: Downloads paralelos de capítulos e páginas com `httpx` (HTTP/2).
- **Rate Limit Inteligente**: Respeita os limites da API v5 (`api.mangadex.org` e `/at-home/server` 40 req/min) e headers `Retry-After` / `X-RateLimit-Retry-After`.
- **Formatos de Saída**:
  - `cbz`: Arquivo `.cbz` com `ComicInfo.xml` embutido (compatível com Komga, Kavita, Tachiyomi/Mihon).
  - `raw`: Pastas organizadas por mangá e capítulo com imagens numeradas.
- **Alvos Suportados**: URLs ou UUIDs de **mangá**, **capítulo**, **lista customizada** e **capas** (`/covers/`).
- **Filtros Avançados**: Idioma (`-l pt-br`, `-l en`, `-l ja`, `-l all`), grupos de scan (`-g`, `--exclude-group`), faixa de capítulos (`--start`, `--end`), volumes (`-v`), `--no-oneshot`, `--data-saver` e deduplicação automática.
- **Autenticação OAuth2 (Personal Client)**: Suporte completo a `auth.mangadex.org` com refresh automático de token e acesso à sua biblioteca (`/user/follows/manga`).
- **MangaDex@Home Seguro**: Nunca envia headers `Authorization` para nós `*.mangadex.network` e renova automaticamente URLs expiradas (`403`).

### Instalação

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -e ".[dev]"
```

### Uso Rápido

```bash
# Baixar um mangá em CBZ (padrão) em português, inglês ou japonês
mdx download "https://mangadex.org/title/<uuid>" -l pt-br
mdx download "https://mangadex.org/title/<uuid>" -l en
mdx download "https://mangadex.org/title/<uuid>" -l ja

# Baixar em todos os idiomas disponíveis
mdx download "https://mangadex.org/title/<uuid>" -l all

# Baixar apenas capítulos 1 a 10 em imagens soltas com data-saver
mdx download <uuid> -f raw --start 1 --end 10 --data-saver

# Buscar mangá no terminal e escolher para baixar
mdx search "Frieren" -l en

# Ver informações e último capítulo lançado
mdx info "https://mangadex.org/title/<uuid>" -l pt-br

# Autenticar com Personal Client e listar/baixar biblioteca seguida
mdx auth login
mdx library
mdx library --download
```

Para mais exemplos, veja [COMANDOS.md](COMANDOS.md).

---

## 🇺🇸 English

Modern async MangaDex (API v5) downloader CLI inspired by `mansuf/mangadex-downloader`, built with `httpx`, `typer`, `rich`, and `pydantic`.

### Features

- **Async & Concurrent**: Parallel chapter and page downloads using `httpx` (HTTP/2).
- **Smart Rate Limiting**: Respects API v5 limits (`api.mangadex.org` and `/at-home/server` 40 req/min) plus `Retry-After` / `X-RateLimit-Retry-After` headers.
- **Output Formats**: `cbz` (with embedded `ComicInfo.xml`) and `raw` (numbered image folders).
- **Supported Targets**: Manga, chapter, custom list, and cover URLs or UUIDs.
- **Filters**: Language (`-l en`, `-l ja`, `-l pt-br`, `-l all`), scanlation groups (`-g`, `--exclude-group`), chapter range (`--start`, `--end`), volumes (`-v`), `--no-oneshot`, `--data-saver`, and deduplication.
- **OAuth2 Personal Client Auth**: Automatic token refresh and followed library access (`mdx library`).

### Quick Usage

```bash
mdx download "https://mangadex.org/title/<uuid>" -l en
mdx download "https://mangadex.org/title/<uuid>" -l ja
mdx download "https://mangadex.org/title/<uuid>" -l all
mdx info "https://mangadex.org/title/<uuid>" -l en
mdx search "Yotsuba" -l en
```

See [COMANDOS.md](COMANDOS.md) for the full command reference.

---

## 🇯🇵 日本語

`mansuf/mangadex-downloader` に着想を得た、モダンで非同期な MangaDex (API v5) ダウンローダー CLI です（`httpx` / `typer` / `rich` / `pydantic` 使用）。

### 主な機能

- **非同期・並列ダウンロード**: `httpx` (HTTP/2) による高速なチャプター・ページ取得。
- **スマートなレート制限対応**: API v5 の制限（`/at-home/server` 40 req/min 含む）と `Retry-After` を自動処理。
- **出力形式**: `ComicInfo.xml` 付きの `cbz` 形式、または連番画像の `raw` フォルダ形式。
- **フィルター**: 言語（`-l ja`, `-l en`, `-l pt-br`, `-l all`）、スキャングループ、話数範囲（`--start`, `--end`）、巻数（`-v`）、`--data-saver`。
- **OAuth2 Personal Client 認証**: トークンの自動更新とフォロー中ライブラリの取得（`mdx library`）。

### クイックスタート

```bash
mdx download "https://mangadex.org/title/<uuid>" -l ja
mdx download "https://mangadex.org/title/<uuid>" -l en
mdx download "https://mangadex.org/title/<uuid>" -l all
mdx info "https://mangadex.org/title/<uuid>" -l ja
mdx search "よつばと" -l ja
```

詳細なコマンド一覧は [COMANDOS.md](COMANDOS.md) をご覧ください。

---

## Créditos e Desenvolvimento / Credits / クレジット

Este projeto foi desenvolvido com o auxílio de inteligência artificial (Antigravity / Gemini).  
This project was developed with AI assistance (Antigravity / Gemini).  
本プロジェクトは AI（Antigravity / Gemini）の支援を受けて開発されました。
