# Entrar com Google

O login via [OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect) é opcional. A configuração padrão mantém o acesso local por e-mail e senha. A autorização para publicar no YouTube fica separada, mesmo quando se usa o mesmo cliente Google.

1. No Google Cloud, configure o consentimento e crie ou selecione um cliente OAuth do tipo aplicativo web. Se o projeto estiver em testes, autorize os usuários de teste.
2. Cadastre como redirecionamento a origem de ZFLOW_URL seguida de `/api/login/google/callback`. No ambiente padrão use `http://127.0.0.1:8000/api/login/google/callback`. Para implantação externa, use HTTPS e não registre parâmetros de consulta no proxy.
3. Defina `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` e `ZFLOW_GOOGLE_LOGIN=1` no ambiente privado. Reinicie o servidor e abra o endereço exato de ZFLOW_URL. Nunca versionar o segredo.
4. Escolha Entrar com Google. A autorização pede somente openid e email. A aplicação verifica assinatura, emissor, cliente, validade, nonce, identificador do usuário e confirmação do e-mail. O código é trocado no servidor com PKCE. O pedido vale dez minutos e fica vinculado ao navegador. O estúdio emite a sessão local e não guarda tokens do Google nesse fluxo.

A conta é identificada pelo campo sub do Google. Um e-mail coincidente com cadastro existente não dá acesso àquela conta. Use o login original. Cadastros Google usam a recuperação de acesso do próprio Google. Quando ZFLOW_INVITE possui valor, somente usuários Google já cadastrados entram por esse método. Novos participantes devem usar o formulário local com convite.

Para desativar, defina `ZFLOW_GOOGLE_LOGIN=0` e reinicie. Sessões já emitidas continuam válidas até a saída ou expiração. Antes de desativar, confirme que os usuários que dependem desse método têm alternativa de acesso.

Execute `python -m unittest test_google_login -v` para testar com assinaturas locais simuladas. A validação com uma conta real permanece pendente das credenciais e do consentimento do titular.
