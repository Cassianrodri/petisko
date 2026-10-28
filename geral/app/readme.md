# Banco de dados e execução

Em desenvolvimento, o site usa SQLite automaticamente. O arquivo persistente é
criado em `app/instance/petisko.sqlite3` e as tabelas são inicializadas ao
iniciar o Flask. Para executar localmente, entre na pasta `geral` e rode:

```bash
pip install -r requirements.txt
python run.py
```

O site estará disponível em `http://127.0.0.1:5000`.

Para produção, configure `DATABASE_URL` nas variáveis de ambiente do provedor
do site e aplique as migrações antes de iniciar o serviço:

```text
DATABASE_URL=mysql+mysqlconnector://usuario:senha@host:3306/petisko
DATABASE_URL=postgresql+psycopg://usuario:senha@host:5432/petisko
```

Use a URL fornecida pelo serviço de banco, incluindo os parâmetros de SSL que
ele exigir. Caracteres especiais em usuário e senha devem estar codificados na
URL. Configurações MySQL legadas com `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`
e `DB_PASSWORD` também são aceitas quando o host não for local.

Depois de configurar o acesso ao banco gerenciado, aplique as migrações:

```bash
flask --app run db upgrade
```

Crie uma conta no formulário de cadastro e selecione o perfil de tutor,
veterinário ou pet shop. Após entrar, os cadastros correspondentes ficam
disponíveis na página "Meus Pets".

O perfil do pet aceita sexo, cor e microchip; a foto pode ser enviada no
prontuário, em JPG, PNG ou WEBP, com limite de 5 MB. Ao publicar um alerta de
desaparecimento, selecione um pet cadastrado para reutilizar seus dados e sua
foto. A foto só fica pública enquanto o alerta estiver com status "perdido".

No cadastro de pet shop, a busca de CEP preenche o endereço com o ViaCEP e
tenta localizar o estabelecimento no mapa com o Nominatim/OpenStreetMap. O
mapa usa tiles vetoriais do OpenFreeMap com MapLibre e exibe a atribuição
requerida a OpenFreeMap, OpenMapTiles e OpenStreetMap.
Também é possível usar a localização do dispositivo. O mapa mostra os
estabelecimentos ativos localizados e pode ordenar por proximidade usando a
localização autorizada pelo visitante.

Em "Configurações", é possível ativar o modo escuro. A preferência fica salva
no navegador e é aplicada em todas as páginas do PETisko nesse dispositivo.

O feed de animais perdidos pode ser consultado sem login e sem cadastrar um
pet. Para publicar um alerta, é necessário entrar na conta e selecionar um pet
que pertença ao usuário.

Na página "Meus Pets", o tutor pode excluir somente os próprios pets. A
exclusão é bloqueada quando há consultas vinculadas, para preservar o
prontuário; sem consultas, alertas, vacinas, acessos e notificações do pet
também são removidos. A conta de pet shop pode excluir somente o próprio
estabelecimento. Veterinários podem excluir a própria conta na página de
perfil; consultas e vacinas são mantidas, e o cadastro profissional ligado a
consultas fica anonimizado e sem vínculo de login. A exclusão da conta é
bloqueada caso ela ainda possua pets cadastrados. Essas permissões são
validadas pela API, independentemente dos botões apresentados no site.

Em bancos gerenciados, aplique a migração após a atualização para permitir que
cadastros profissionais anonimizados mantenham as consultas:

```bash
flask --app run db upgrade
```
