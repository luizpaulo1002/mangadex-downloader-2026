# Comandos Úteis / Useful Commands / 便利なコマンド — `mangadex-dl` (`mdx`)

Todos os comandos abaixo assumem que você está na pasta do projeto.  
Se o ambiente virtual estiver ativado (`.\.venv\Scripts\activate`), use `mdx ...`; caso contrário, use `.\.venv\Scripts\mdx.exe ...`.

> **EN:** Run from the project root (`mdx ...` inside `.venv`, or `.\.venv\Scripts\mdx.exe ...`).  
> **JA:** プロジェクトのルートディレクトリで実行してください（`.venv` 有効時は `mdx ...`、未有効時は `.\.venv\Scripts\mdx.exe ...`）。

---

## 1. Informações e Busca / Info & Search / 情報と検索

```powershell
# Ver informações, total de capítulos e último capítulo lançado (pt-br / en / ja / all)
mdx info "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l pt-br
mdx info "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l en
mdx info "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l ja
mdx info "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l all

# Buscar mangá por nome (seleção interativa) / Search manga interactively / タイトル検索
mdx search "Yotsuba" -l pt-br
mdx search "Yotsuba" -l en
mdx search "よつばと" -l ja

# Buscar apenas exibindo a tabela (sem perguntar para baixar) / Table only / 検索結果のみ表示
mdx search "Frieren" -n 15 --no-interactive
```

---

## 2. Downloads / ダウンロード

```powershell
# Baixar mangá completo em CBZ (pt-br, en, ja ou todos os idiomas)
mdx download "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l pt-br
mdx download "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l en
mdx download "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l ja
mdx download "https://mangadex.org/title/58be6aa6-06cb-4ca5-bd20-f1392ce451fb/yotsuba-to" -l all

# Baixar combinando idiomas / Multiple languages / 複数言語を同時指定
mdx download <URL_OU_UUID> -l pt-br -l en -l ja

# Baixar em imagens soltas (pastas por capítulo) / Raw image folders / 画像フォルダ形式で保存
mdx download <URL_OU_UUID> -l en -f raw

# Escolher pasta de saída personalizada / Custom output directory / 出力先フォルダを指定
mdx download <URL_OU_UUID> -l ja -o "C:\Mangas"

# Baixar faixa específica de capítulos (ex: 10 ao 25) / Chapter range / 話数範囲を指定
mdx download <URL_OU_UUID> -l en --start 10 --end 25

# Baixar apenas a partir de um capítulo (ex: 50 em diante) / From chapter 50+ / 第50話以降
mdx download <URL_OU_UUID> -l ja --start 50

# Baixar volumes específicos / Specific volumes / 巻数を指定
mdx download <URL_OU_UUID> -l en -v 1 -v 2

# Baixar com imagens compactadas / Compressed images / 軽量画像モード
mdx download <URL_OU_UUID> -l en --data-saver

# Incluir todas as capas de volumes junto com o download / Include covers / 表紙も保存
mdx download <URL_OU_UUID> -l ja --covers

# Baixar apenas as capas de um mangá / Covers only / 表紙のみダウンロード
mdx download "https://mangadex.org/covers/<MANGA_UUID>"

# Baixar um único capítulo pela URL / Single chapter / 単一チャプター
mdx download "https://mangadex.org/chapter/<CHAPTER_UUID>"

# Baixar todos os mangás de uma lista customizada / Custom list / カスタムリスト
mdx download "https://mangadex.org/list/<LIST_UUID>" -l en

# Juntar capítulos .cbz em um único .cbz por volume / Merge CBZ by volume / 巻ごとにCBZを結合
mdx merge-volumes ".\downloads\Yotsuba&!"
mdx merge-volumes ".\downloads\Yotsuba&!" -o ".\Volumes" --delete-chapters
```

---

## 3. Filtros de Scan e Concorrência / Filters & Concurrency / フィルターと並列設定

```powershell
# Baixar apenas de um grupo de scan específico / Specific group / グループ指定
mdx download <URL_OU_UUID> -l en -g "GroupName"

# Excluir um grupo de scan / Exclude group / グループ除外
mdx download <URL_OU_UUID> -l en --exclude-group "ExcludedGroup"

# Ignorar oneshots / Skip oneshots / 読切をスキップ
mdx download <URL_OU_UUID> -l ja --no-oneshot

# Manter capítulos duplicados de grupos diferentes / Keep duplicates / 重複を許可
mdx download <URL_OU_UUID> -l en --no-dedup

# Ajustar concorrência de capítulos e páginas / Concurrency / 並列数設定
mdx download <URL_OU_UUID> -l en --chapters-concurrency 3 --pages-concurrency 6

# Forçar porta 443 nos servidores MangaDex@Home / Force port 443 / ポート443を強制
mdx download <URL_OU_UUID> -l ja --force-port-443
```

---

## 4. Autenticação (OAuth2) e Biblioteca / Auth & Library / 認証とライブラリ

```powershell
# Fazer login / Login / ログイン
mdx auth login

# Verificar status da autenticação / Auth status / 認証状態を確認
mdx auth status

# Remover credenciais salvas / Logout / ログアウト
mdx auth logout

# Listar mangás seguidos / List followed manga / フォロー中の作品一覧
mdx library

# Baixar todos os mangás seguidos / Download followed manga / フォロー作品をすべてダウンロード
mdx library --download -l pt-br
mdx library --download -l en
mdx library --download -l ja
```

---

## 5. Outros / Other / その他

```powershell
# Ver versão instalada / Version / バージョン表示
mdx version

# Ver ajuda / Help / ヘルプ
mdx --help
mdx download --help
```
