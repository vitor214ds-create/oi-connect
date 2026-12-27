# Operação local

Siga o README. O inicializador abre o servidor no loopback pela porta 8000 e supervisiona worker.py. Use python start.py --no-browser para iniciar sem abrir a janela. Para parar, use Ctrl+C no terminal. Evite iniciar duas cópias. O worker impede execução simultânea por trava de arquivo, seleciona renderizações em transação e executa uma por vez. O relógio da agenda funciona em outra thread. Tarefas em execução são reavaliadas no reinício. Envios incertos exigem conferência na rede.

A pasta privada data contém studio.db, originais, logos, miniaturas e exportações. A configuração opcional fica em .env baseado em .env.example. Use caminhos absolutos para ZFLOW_DATA. O limite inicial é 2048 MiB por arquivo. Escolha um disco local, fora de pastas de sincronização ou de repositórios públicos. Além dos originais, reserve espaço para renderizações, prévias e ZIPs.

Para transcrição opcional instale faster-whisper no mesmo ambiente e indique em ZFLOW_WHISPER_MODEL a pasta de pesos locais compatíveis. Para sugestões de IA defina ZFLOW_OLLAMA com o nome do modelo instalado no Ollama local, porta 11434. Revise qualquer texto gerado. Os fluxos com legendas manuais e rascunhos por regras independem desses modelos.

## Backup e retorno

Pare a API e o worker. A partir da pasta do projeto, com o ambiente ativado, execute os comandos em momentos separados. No Windows substitua python por .venv\Scripts\python.exe se necessário.

~~~sh
python backup.py create copia.zip
python backup.py restore copia.zip data-recuperada
~~~

Mantenha o ZIP em armazenamento privado criptografado. O ZIP não tem criptografia própria e inclui dados de todos os usuários. Guarde a chave Fernet e o .env separadamente. Restaure apenas backups próprios confiáveis em uma pasta nova. Aponte ZFLOW_DATA para o novo caminho, inicie, entre de novo, confira mídia, acessos e agenda antes de reativar tarefas. Não apague a pasta anterior até validar. Nunca envie cópias de dados ao GitHub.

## Custos e restrições

Sem assinatura contratada e sem necessidade de API paga para edição local. Disco, energia, conexão e computador são do operador. Não há garantia de disponibilidade 24 horas. Para hospedar são necessários processos de longa duração, disco privado persistente, HTTPS, revisão de segurança, backups e definição de orçamento. Um servidor de páginas estáticas não executa o backend. Os custos externos dependem de volume e provedor.

## Servidor privado com Docker Compose

Copie .env.example para .env em uma máquina privada. Defina ZFLOW_INVITE com um valor aleatório exclusivo de pelo menos 24 caracteres, por exemplo a saída de `openssl rand -hex 24`. Não o versione. Use a URL local padrão. Inicie com `docker compose up -d --build --wait`. Confira `http://127.0.0.1:8000/api/health`. Os três indicadores devem estar ativos. Um contêiner executa o serviço e o worker, com o volume studio-data em /var/lib/zflow. Use uma única réplica. Não execute down com a opção -v.

Antes de atualizar, pare as operações e execute `docker compose stop`. Use um diretório novo e exclusivo para cada cópia em Linux com Docker convencional e UID 10001 disponível.

~~~sh
dest=$(mktemp -d "$HOME/zflow-backup.XXXXXXXX")
sudo chown 10001:10001 "$dest"
docker compose run --rm --no-deps -v "$dest:/backup" studio python backup.py create /backup/studio-$(date +%s).zip
sudo chown -R "$(id -u):$(id -g)" "$dest"
docker compose up -d --wait
~~~

Para acesso externo, primeiro configure domínio HTTPS, proxy no host, origem ZFLOW_URL correspondente e proteção de acesso. A configuração fornecida escuta somente em 127.0.0.1 no host. Os modelos de IA do computador não são incluídos na imagem. A hospedagem externa não foi ativada.

## Atualização no Windows pelo instalador

O instalador usa %LOCALAPPDATA%\ZFlowStudio como base. O arquivo .env dessa pasta tem precedência sobre o .env da revisão para chaves explicitamente preenchidas, mantendo a precedência do ambiente do processo. A primeira migração aceita uma única configuração anterior. Caso existam várias, identifique a que pertence ao banco antes de prosseguir. Se o banco já contiver vínculos, o verificador exige uma chave capaz de ler todos eles. Jamais gere outra chave para reparar uma perda. Proteja separadamente o .env e o ZIP do backup. O caminho do navegador é local. Não exponha a porta 8000 diretamente à internet.

O diagnóstico cria mídia sintética com H.264 e AAC e verifica a disponibilidade do filtro de legendas. A abertura automática espera confirmação do servidor, worker e FFmpeg. Se outro processo ocupar a porta, o instalador não mata o processo. Não confie apenas em diagnostico.json depois de fechar a janela, pois o arquivo registra a última inicialização.
