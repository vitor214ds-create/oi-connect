# Validação · 27/12/2026

[Execução aprovada no GitHub Actions](https://github.com/vitor214ds-create/oi-connect/actions/runs/52070583668) sobre 3ed0571. Ambiente Linux limpo com Python 3.12, FFmpeg e Chromium. O artefato telas-sinteticas inclui 37 capturas, com retenção de três dias. [Painel inicial](painel.jpg).

- python -m unittest test_social test_schedule test_backup — 21 testes aprovados. Redes com respostas simuladas, agenda em SQLite temporário, restauração em destino novo. Lotes isolados de 50, 350 e 1.500 registros, concorrência, duplicação, horário, edição, cancelamento, perda de conexão, expiração e limites.
- python test_flow.py — aprovado. Cadastro, login, recuperação, origem recusada, separação de usuários, arquivo inválido, duplicata e dez arquivos de teste enviados em blocos. Interrupção forçada do worker, reinício, dez exportações reais com FFmpeg, 1080 × 1920 H.264/AAC. Comparação dos quadros de uma prévia curta e exportação pelo framemd5. Diferença de duração de áudio e vídeo inferior a 120 ms no caso medido. Não mede sincronismo perceptual de toda mídia possível.
- python test_ui.py — aprovado. Instale playwright e execute python -m playwright install chromium em ambiente isolado com a porta 8000 livre. Cadastro, importação, prévia, exportação, agendamento assistido e navegação pelas 18 telas. Larguras 360, 390, 430, 768, 1024, 1366, 1440 e 1920. Nenhum erro de console, exceção de página, resposta HTTP 400 ou superior ou excesso horizontal acima de 1 px registrado nesse percurso. Revisão das montagens em 390 e 1366 e do painel inicial. Não cobre todos os controles nem dispositivos físicos.
- python -m compileall -q . e node --check nos scripts passaram localmente. A interface é servida diretamente, sem compilação npm.

Sem publicação externa. Não foram testados OAuth ao vivo, Windows nativo, modelos locais de IA, carga prolongada de mídia grande ou segurança de produção. O ambiente local emitiu aviso de depreciação de httpx no TestClient.
