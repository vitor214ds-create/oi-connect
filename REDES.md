# Contas e publicação externa

## Estado da entrega

Os transportes e confirmações foram exercitados com respostas simuladas. **Bloqueado por dependência externa** para OAuth e publicação em contas reais. São necessários aplicativo do provedor, revisão quando exigida, consentimento e teste específico autorizado. Não houve publicação real. O modo assistido funciona sem segredos.

## Preparar o servidor

1. Defina `ZFLOW_URL` igual à origem usada pelo navegador, sem caminho. Em desenvolvimento, abra exatamente `http://127.0.0.1:8000` quando essa origem for aceita pelo provedor. A sessão precisa sobreviver ao retorno. Para provedores que exigirem HTTPS, use domínio próprio com HTTPS e infraestrutura segura. Não exponha o servidor local diretamente à internet.
2. Gere a chave uma vez com `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Guarde o resultado em `ZFLOW_TOKEN_KEY` no ambiente da API e do worker. Preserve uma cópia privada separada do banco. Uma nova chave torna os vínculos anteriores ilegíveis. Nunca envie chave, tokens, mídia privada ou arquivo .env ao Git.
3. Configure apenas os provedores desejados. Cadastre as URLs exatas de retorno concatenando a origem e cada caminho da tabela. Reinicie API e worker. Desative registro de parâmetros de URL no proxy e no servidor para evitar persistir códigos OAuth. Cada solicitação de vínculo expira em dez minutos e só pode ser usada uma vez.
4. Entre em Contas, clique em Conectar e aprove as permissões no provedor. Confira o perfil, selecione Testar conexão e repita para contas adicionais. Esse teste confirma a identidade. A permissão para publicar requer validação no provedor.
5. Para remover o acesso, revise e pause os agendamentos, desconecte a conta e revogue o aplicativo no painel de segurança da rede. A remoção local exclui a credencial desse vínculo e não revoga acessos de outras contas.

|Destino|Ambiente|Retorno OAuth|Escopos|
|---|---|---|---|
|YouTube|GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET|/api/social/callback/YouTube|youtube.upload e youtube.readonly|
|Facebook|META_CLIENT_ID, META_CLIENT_SECRET, META_VERSION|/api/social/callback/Facebook|pages_show_list, pages_read_engagement, pages_manage_posts|
|Instagram|mesmos parâmetros da Meta|/api/social/callback/Instagram|pages_show_list, pages_read_engagement, instagram_basic, instagram_content_publish|
|Pinterest|PINTEREST_CLIENT_ID, PINTEREST_CLIENT_SECRET|/api/social/callback/Pinterest|user_accounts:read, boards:read, pins:read, pins:write|
|TikTok|TIKTOK_CLIENT_ID (client_key), TIKTOK_CLIENT_SECRET|/api/social/callback/TikTok|user.info.basic|

## Verificação por rede

- **YouTube**. Habilite a Data API v3 e crie um cliente OAuth para aplicativo web. Defina público infantil e visibilidade na agenda. O envio usa [sessão retomável](https://developers.google.com/youtube/v3/guides/using_resumable_upload_protocol) com consulta de posição na conexão interrompida. Após reiniciar o processo, faça conferência manual de envios ambíguos. O worker aguarda processamento e confere a visibilidade solicitada. Um envio confirmado como privado permanece privado. Confira as [cotas e condições de auditoria](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits) do seu projeto antes de aumentar o volume de envios. O agendamento é local. Não há classificação garantida como Short nem antecipação por publishAt.
- **Facebook**. Configure Facebook Login e a versão Graph ativa do aplicativo no formato vNN.N. Selecione Páginas nas quais você possa criar conteúdo. A aplicação envia o arquivo para a sessão de [Reels](https://www.postman.com/meta/facebook/documentation/r56bjfd/facebook-api) e verifica a fase de publicação. Reconecte quando a autorização expirar.
- **Instagram**. Neste fluxo, use perfil profissional vinculado a uma Página e Facebook Login. Disponibilize o arquivo final em HTTPS acessível à Meta pelo tempo do processamento. Verifique que a URL aponta exatamente ao vídeo autorizado, sem segredos no endereço. O [contêiner de Reel](https://www.postman.com/meta/instagram/request/5kkpkh6/upload-a-reel-to-an-ig-container) deve finalizar antes do envio. A verificação consulta o identificador e o link do Reel. Sem hospedagem adequada, escolha o modo assistido.
- **Pinterest**. Solicite acesso ao aplicativo v5. Use Ver pastas para escolher a pasta autorizada. O envio registra a mídia, transfere o arquivo, espera o [processamento](https://developers.pinterest.com/docs/api/v5/media-get/) e consulta o Pin criado. Use somente destinos HTTPS permitidos.
- **TikTok**. Utilize a exportação e publicação manual. As [diretrizes de compartilhamento](https://developers.tiktok.com/doc/content-sharing-guidelines/) restringem ferramentas limitadas a contas da própria equipe. A entrega não solicita acesso Direct Post.

## Operação e limites

Ao programar, confirme rede, conta, arquivo, horário, direitos de uso, público e conteúdo com atenção. Em caso de tempo esgotado, consulte a plataforma antes de agir. Uma resposta incerta depois de iniciado o envio bloqueia repetição automática. Confirme o resultado no painel da rede e preserve a evidência. Isole o primeiro teste a um vídeo próprio autorizado e uma conta aprovada. Valide ID, link, horário e visibilidade antes de ampliar a operação.

Meta exige reconexão ao expirar. Google e Pinterest podem renovar a autorização com o refresh token entregue pelo provedor. Teste novamente após revogação ou mudança de permissões. A tela de relatórios consulta contagens sob demanda para itens automáticos confirmados, sem inventar valores ausentes. São instantâneos na tela, sem série histórica. Limites de uso, disponibilidade de métricas e custos de hospedagem dependem das contas e dos planos escolhidos.

Para testes de transporte isolados, execute `python -m unittest test_social -v`. Nenhum fixture acessa redes reais.

## Múltiplos perfis

O vínculo é individual por usuário, rede e identificador externo. O estúdio não impõe teto de dez contas por rede. Cada lote aceita até 250 destinos e 10 mil publicações. Cotas, elegibilidade, permissões, revisão e limites de cada provedor continuam aplicáveis. Os testes com 15 perfis por rede são isolados. Não representam aprovação dos provedores.

- Autorize um canal por vez no YouTube. O sistema bloqueia uma resposta ambígua com múltiplos canais para o mesmo token. No Pinterest cada perfil tem sua própria lista de pastas. A Meta pode listar várias páginas e perfis elegíveis em uma autorização.
- Para identificar perfis TikTok, habilite [Login Kit para web](https://developers.tiktok.com/doc/login-kit-web/) com origem HTTPS e retorno completo idêntico ao cadastrado. Use a chave do aplicativo em TIKTOK_CLIENT_ID. O servidor consulta [o perfil básico](https://developers.tiktok.com/doc/tiktok-api-v2-get-user-info/) e oferece renovação. Não há permissão de envio nesse vínculo. A publicação continua assistida e a sessão na rede precisa ser conferida pelo operador.
- A seleção não escolhe automaticamente a primeira conta. O modo assistido sem vínculo é explícito. A aprovação usa a lista revisada. Um destino automático inválido não é substituído por outro perfil. Para trocar um destino já agendado, cancele a publicação ainda pendente e crie outra. Em estado incerto confira a rede antes de repetir.

## Assistente do Windows

No instalador atual, a chave local é gerada apenas quando não existe chave nem vínculo anterior. Para cadastrar os IDs e segredos de aplicativos, abra `%LOCALAPPDATA%\ZFlowStudio\Configurar redes.bat`. Os valores ficam no .env privado nessa pasta. Não envie dados secretos para a conversa, GitHub ou prévia. Reinicie o estúdio e confira a lista de pendências em Contas conectadas. Os campos de configuração são locais ao servidor. Os vínculos de cada perfil pertencem à conta que os autorizou. A identidade TikTok requer HTTPS, mesmo para o fluxo assistido com perfil vinculado. O modo assistido sem vínculo continua disponível.
