# Matriz de viabilidade · 27/12/2026

Custo inicial local de serviços R$ 0. Computador, disco, energia e internet do operador. Sem contratação. Cada linha indica método, permissão, limite, alternativa e validação.

|Função|Método e permissão|Limite e dependência|Alternativa|Aceite|
|---|---|---|---|---|
|Mídia|[FFmpeg](https://ffmpeg.org/ffmpeg-filters.html), leitura de arquivos autorizados|CPU, disco, codecs|reduzir resolução|FFprobe e comparação visual|
|Fila|[SQLite WAL](https://sqlite.org/wal.html) local privado|um escritor, máquina ligada|[Postgres](https://www.postgresql.org/docs/current/sql-select.html) e [Supabase](https://supabase.com/pricing) sujeitos a quotas|reinício sem duplicar|
|YouTube|[videos.insert](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert), youtube.upload|quota e auditoria do projeto|Studio|ID e privacidade conferidos|
|Instagram|[Meta](https://developers.facebook.com/docs/instagram-platform/content-publishing/), instagram_content_publish|conta profissional, mídia acessível, revisão|assistida|container concluído e ID|
|Facebook|[Reels](https://developers.facebook.com/docs/video-api/guides/reels-publishing/), pages_manage_posts|Página e revisão|assistida|status publicado|
|Pinterest|[v5](https://developers.pinterest.com/docs/getting-started/make-an-api-call/), pins:write, boards:read|aprovação, pasta, limite do app|assistida|ID de Pin|
|TikTok|[Content Posting](https://developers.tiktok.com/docs/en/content-posting-api-get-started), video.publish|auditoria, finalidade elegível e consentimento|exportação assistida por padrão|confirmação remota|
|Legendas|SRT e modelo local opcional|memória e pesos autorizados|digitação|vídeo legendado|

Referências de interação [agenda multicanal](https://metricool.com/metricool-vs/) e [revisão de legendas](https://www.canva.com/pt_br/recursos/colocar-legenda-video/). Usar calendário com prévia antes de confirmar e edição antes de exportar. Limites externos devem ser conferidos com o app autorizado, sem pressupor cotas fixas.
