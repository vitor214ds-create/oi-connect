# Validação · 27/12/2026

[Execução aprovada no GitHub Actions](https://github.com/vitor214ds-create/oi-connect/actions/runs/52070583668) sobre 3ed0571. Ambiente Linux limpo com Python 3.12, FFmpeg e Chromium. O artefato telas-sinteticas inclui 37 capturas, com retenção de três dias. [Painel inicial](painel.jpg).

- python -m unittest test_social test_schedule test_backup — 21 testes aprovados. Redes com respostas simuladas, agenda em SQLite temporário, restauração em destino novo. Lotes isolados de 50, 350 e 1.500 registros, concorrência, duplicação, horário, edição, cancelamento, perda de conexão, expiração e limites.
- python test_flow.py — aprovado. Cadastro, login, recuperação, origem recusada, separação de usuários, arquivo inválido, duplicata e dez arquivos de teste enviados em blocos. Interrupção forçada do worker, reinício, dez exportações reais com FFmpeg, 1080 × 1920 H.264/AAC. Comparação dos quadros de uma prévia curta e exportação pelo framemd5. Diferença de duração de áudio e vídeo inferior a 120 ms no caso medido. Não mede sincronismo perceptual de toda mídia possível.
- python test_ui.py — aprovado. Instale playwright e execute python -m playwright install chromium em ambiente isolado com a porta 8000 livre. Cadastro, importação, prévia, exportação, agendamento assistido e navegação pelas 18 telas. Larguras 360, 390, 430, 768, 1024, 1366, 1440 e 1920. Nenhum erro de console, exceção de página, resposta HTTP 400 ou superior ou excesso horizontal acima de 1 px registrado nesse percurso. Revisão das montagens em 390 e 1366 e do painel inicial. Não cobre todos os controles nem dispositivos físicos.
- python -m compileall -q . e node --check nos scripts passaram localmente. A interface é servida diretamente, sem compilação npm.

Sem publicação externa. Não foram testados OAuth ao vivo, Windows pessoal, modelos locais de IA, carga prolongada de mídia grande ou segurança de produção. O ambiente local emitiu aviso de depreciação de httpx no TestClient.
Windows Server 2025 · [Execução 52072441963](https://github.com/vitor214ds-create/oi-connect/actions/runs/52072441963). Após corrigir a extração, o instalador baixou o ZIP c1df467 e iniciou Iniciar.bat --no-browser. Cadastro temporário, API e worker confirmados. Python e FFmpeg foram preparados pela automação de teste. A instalação desses dois pacotes pelo WinGet e a abertura do navegador pessoal não foram exercitadas.

## Auditoria de prontidão, 27/12/2026

[Execução de regressão 52075925049](https://github.com/vitor214ds-create/oi-connect/actions/runs/52075925049) aprovada no código 9b34730. 23 testes unitários e de integração, dez exportações FFmpeg, versão local em Chromium e prévia Vite com 18 rotas em 390 e 1366 px. O teste novo reproduziu o envio indevido ao adaptador simulado após retirada da autorização. A correção pausa o original e as versões agendadas, impede nova programação sem autorização, exige retomada explícita e confere a marcação antes de iniciar a entrega. O teste de ZIP verificou a integridade e o descarte após download. Nenhum envio externo.

No navegador conectado a prévia direta abriu o painel e editor. O histórico interno do Lovable indicou falha de build e prévia desatualizada apesar do build Vite aprovado no GitHub. Não houve confirmação da instalação pessoal. A porta 8000 recusou conexão em duas consultas. Essa observação não informa se os arquivos estão instalados.

A revisão 41805f1 passou nas duas verificações finais. [Windows 52076027115](https://github.com/vitor214ds-create/oi-connect/actions/runs/52076027115) iniciou API e worker pelo instalador com pré-requisitos disponíveis. [Linux 52076027102](https://github.com/vitor214ds-create/oi-connect/actions/runs/52076027102) repetiu os testes da aplicação, Chromium e prévia.

## Segunda auditoria de 27/12/2026

A configuração TypeScript da prévia foi corrigida e o link de edição abriu no Lovable. [Chromium e FFmpeg](https://github.com/vitor214ds-create/oi-connect/actions/runs/52132614142) confirmaram 33 testes, 10 exportações no aplicativo, 18 telas e download WebM do editor rápido com vídeo 1080 × 1920 e trilha de áudio decodificáveis. O teste usou vídeo e tom sintéticos, verificou a exigência de autorização e selecionou o intervalo de 0,5 a 3,5 s. Não avaliou a precisão do corte por quadro do navegador nem o caminho MP4 do MediaRecorder.

[Servidor isolado](https://github.com/vitor214ds-create/oi-connect/actions/runs/52132670806) testou imagem, saúde da API, convite, mídia, fila e recriação do contêiner mantendo sessão, vídeo e renderização concluída. O teste usa o FFmpeg do contêiner, lendo o vídeo do tmpfs pelo próprio processo. O resultado não depende de FFmpeg no host.

A geração de SRT real revelou uma versão incompatível de PyAV. Após fixar 16.0.1, o Whisper reconheceu vocabulário em português. A geração de texto excedeu o tempo de espera de 120 s sem limite de saída. A revisão 922d4ae limitou a geração a 320 tokens. No computador conectado, /api/health ainda retornou ERR_CONNECTION_REFUSED. A Railway solicitou login. OAuth real, permissões, postagens, métricas externas e instalação pessoal continuam sem validação.

[IA em CPU Linux](https://github.com/vitor214ds-create/oi-connect/actions/runs/52132989688) aprovada. Whisper Tiny gerou SRT e o Ollama com Qwen 2.5 0.5B devolveu texto pela API autenticada. Trata-se de verificação funcional sobre material sintético, sem avaliação editorial ou garantia de qualidade.

Uma execução de test_ui.py falhou ao remover o banco temporário após o desligamento. O Uvicorn reenviava SIGTERM antes do encerramento do worker. A correção espera o fim do supervisor antes desse reenvio. Três testes locais em sequência confirmaram que não restaram filhos do servidor. O teste de interface agora verifica a saída dos processos em Linux.

## Validação final da distribuição

Código 0c66ca1, instalador 7a3bb74. Passaram [regressão do código](https://github.com/vitor214ds-create/oi-connect/actions/runs/52133277641), [servidor privado](https://github.com/vitor214ds-create/oi-connect/actions/runs/52133277644), [Windows Server 2025](https://github.com/vitor214ds-create/oi-connect/actions/runs/52133302173) e [regressão da distribuição](https://github.com/vitor214ds-create/oi-connect/actions/runs/52133302144). Windows usou Python 3.12 e FFmpeg previamente preparados, baixou o ZIP, iniciou o servidor, cadastrou uma conta efêmera e confirmou o worker. Nova execução local de test_flow.py aprovada com 10 exportações, verificação de quadros, áudio, recuperação, isolamento, revogação e ZIP de uso único. Verificações de sintaxe Python e JavaScript aprovadas. Sem autorização ou envio a contas reais.

## Seleção de contas · 27/12/2026

[Primeira regressão](https://github.com/vitor214ds-create/oi-connect/actions/runs/52154288406) e [seletor na prévia](https://github.com/vitor214ds-create/oi-connect/actions/runs/52154395850) aprovados. Foram usados 15 perfis sintéticos com o mesmo nome para cada uma das cinco redes. O teste conferiu os vínculos criptografados e o proprietário. A agenda recebeu um vídeo com 75 destinos. Foram conferidos os 60 pares de conta e identificador entregues ao adaptador simulado e 15 tarefas manuais do TikTok. O perfil trocado sem nova revisão, a rede incompatível, o ID desconhecido, a pasta ausente de uma conta do Pinterest e o token de YouTube com vários canais foram recusados.

No Chromium, o teste da aplicação trocou os perfis 14 e 12 do Facebook antes da aprovação, descartou a seleção automática e agendou somente uma tarefa assistida. Na demonstração foram selecionados cinco perfis, um por rede. No navegador conectado, o perfil 15 do Pinterest permaneceu selecionado ao buscar e selecionar o perfil 13 do Instagram. A seleção foi limpa. O servidor local em 127.0.0.1:8000 recusou conexão. Nenhum vínculo real foi criado.

A suíte local ampliada passou em 37 testes com `python -m unittest test_social test_schedule test_backup test_insights test_google_login test_hosting test_multi`. O teste adicional exercitou 15 retornos de login TikTok com transporte simulado, uso único do estado, reconexão de uma conta sem duplicidade e renovação do token. O aviso de depreciação do TestClient local permanece. A autorização em cada provedor, a capacidade efetiva de uma conta real e a publicação externa permanecem sem homologação.

O [instalador Windows](https://github.com/vitor214ds-create/oi-connect/actions/runs/52154569499) baixou a revisão 0564861 e confirmou API e worker com pré-requisitos preparados. [Validação da distribuição](https://github.com/vitor214ds-create/oi-connect/actions/runs/52154569534) e [regressão com o teste de reconexão](https://github.com/vitor214ds-create/oi-connect/actions/runs/52154647241) aprovadas. O código do aplicativo é o mesmo nas duas execuções. A segunda adicionou somente o teste.

## Instalação e diagnóstico · 27/12/2026

[Windows Server 2025](https://github.com/vitor214ds-create/oi-connect/actions/runs/52158603422) validou o instalador 0d720ec e a aplicação f561674 com Python 3.12 e FFmpeg disponíveis. Confirmados download e extração, H.264, AAC, filtro de legendas, cadastro temporário, worker, arquivo de diagnóstico, geração da configuração e arquivos de abertura e reabertura do servidor ativo. Não incluiu WinGet sem pré-requisitos, abertura da janela gráfica de configuração, credenciais reais nem instalação pessoal.

O [servidor privado](https://github.com/vitor214ds-create/oi-connect/actions/runs/52158563239) passou no teste de persistência. A [regressão da aplicação](https://github.com/vitor214ds-create/oi-connect/actions/runs/52158563223) passou. Localmente, 42 testes aprovados com python -m unittest test_social test_schedule test_backup test_insights test_google_login test_hosting test_multi test_setup. Os testes novos cobrem preservação da chave, cópia de segurança, configuração antiga, recusa de substituição de chave sem acesso ao vínculo, edição de campos e saída de vídeo.

A [distribuição final](https://github.com/vitor214ds-create/oi-connect/actions/runs/52158603522) repetiu as verificações no Linux com Chromium. A prévia no Lovable permanece separada do servidor local.
