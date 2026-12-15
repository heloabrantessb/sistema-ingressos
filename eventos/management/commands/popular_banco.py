"""Popula o banco de desenvolvimento com dados fictícios.

Uso:
    uv run python manage.py popular_banco            # cria o que ainda não existe
    uv run python manage.py popular_banco --limpar   # apaga os dados fictícios e recria

O comando pode ser executado mais de uma vez: eventos são identificados
pelo título e compradores pelo username, então nada é duplicado.
Os pedidos só são criados se os compradores fictícios ainda não tiverem nenhum.
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from eventos.models import Comprador, Evento, Ingresso, ItemPedido, Pedido, TipoIngresso

SENHA_PADRAO = 'senha12345'

# Cada evento: (dias até o evento, dias até o fim das vendas, status, dados, tipos de ingresso)
# Tipos de ingresso: (nome, descrição, preço, estoque, limite por comprador, ativo)
EVENTOS = [
    {
        'titulo': 'Festival Rock na Praia',
        'descricao': 'Dois palcos, dez bandas e o pôr do sol na beira do mar. '
                     'Food trucks e área de descanso no local.\n\n'
                     'Proibida a entrada de menores de 16 anos desacompanhados.',
        'local': 'Praia Mole, Florianópolis - SC',
        'dias_evento': 30, 'dias_fim_vendas': 29, 'status': Evento.Status.PUBLICADO,
        'tipos': [
            ('Pista', 'Acesso à área geral em frente aos palcos.', '180.00', 500, 4, True),
            ('Pista Premium', 'Área mais próxima do palco, com bar exclusivo.', '350.00', 150, 2, True),
            ('Camarote Open Bar', 'Camarote coberto com open bar e banheiros privativos.', '650.00', 40, 2, True),
        ],
    },
    {
        'titulo': 'Noite do Riso: Stand-up Comedy',
        'descricao': 'Quatro comediantes da nova geração apresentam seus melhores textos '
                     'em uma noite de humor sem filtro.',
        'local': 'Teatro Gazeta, São Paulo - SP',
        'dias_evento': 10, 'dias_fim_vendas': 10, 'status': Evento.Status.PUBLICADO,
        'tipos': [
            ('Plateia', 'Assento numerado na plateia.', '80.00', 200, 4, True),
            ('Mesa VIP', 'Mesa para duas pessoas próxima ao palco, com petiscos.', '150.00', 20, 2, True),
        ],
    },
    {
        'titulo': 'Concerto de Natal da Orquestra Sinfônica',
        'descricao': 'Clássicos natalinos e trechos de O Quebra-Nozes, com participação '
                     'do coral infantil municipal.',
        'local': 'Sala Cecília Meireles, Rio de Janeiro - RJ',
        'dias_evento': 8, 'dias_fim_vendas': 7, 'status': Evento.Status.PUBLICADO,
        'tipos': [
            ('Setor A', 'Plateia central.', '120.00', 180, 4, True),
            ('Setor B', 'Plateia lateral e balcão.', '90.00', 220, 4, True),
            ('Meia-entrada', 'Estudantes, idosos e PCD. Apresentar documento na entrada.', '45.00', 100, 1, True),
        ],
    },
    {
        'titulo': 'Tech Summit Brasil 2027',
        'descricao': 'Palestras sobre IA, desenvolvimento web e carreira em tecnologia, '
                     'com workshops práticos e área de networking.',
        'local': 'Centro de Convenções, Belo Horizonte - MG',
        'dias_evento': 60, 'dias_fim_vendas': 55, 'status': Evento.Status.PUBLICADO,
        'tipos': [
            ('Ingresso 1 dia', 'Acesso a todas as palestras de um dos dias.', '450.00', 300, 3, True),
            ('Passaporte 2 dias', 'Acesso aos dois dias e aos workshops.', '790.00', 150, 3, True),
            ('Estudante (lote promocional)', 'Lote promocional encerrado.', '220.00', 50, 1, False),
        ],
    },
    {
        'titulo': 'Samba de Raiz no Terreiro',
        'descricao': 'Roda de samba com feijoada e os grandes clássicos do gênero.',
        'local': 'Quadra da Vila, Salvador - BA',
        'dias_evento': 15, 'dias_fim_vendas': 14, 'status': Evento.Status.PUBLICADO,
        'tipos': [
            ('Entrada', 'Acesso à roda de samba.', '60.00', 0, 4, True),
            ('Entrada + Feijoada', 'Acesso e um prato de feijoada.', '95.00', 0, 4, True),
        ],
    },
    {
        'titulo': 'Feira Gastronômica do Cerrado',
        'descricao': 'Produtores locais, chefs convidados e aulas abertas de culinária. '
                     'Ingressos em breve.',
        'local': 'Parque da Cidade, Brasília - DF',
        'dias_evento': 45, 'dias_fim_vendas': 44, 'status': Evento.Status.PUBLICADO,
        'tipos': [],
    },
    {
        'titulo': 'Workshop de Fotografia Urbana',
        'descricao': 'Saída fotográfica guiada pelo centro histórico, com revisão das fotos ao final.',
        'local': 'Centro Histórico, Recife - PE',
        'dias_evento': 2, 'dias_fim_vendas': -1, 'status': Evento.Status.PUBLICADO,
        'tipos': [
            ('Vaga', 'Inclui material de apoio. Traga sua câmera ou celular.', '130.00', 12, 1, True),
        ],
    },
    {
        'titulo': 'Maratona de Cinema Clássico',
        'descricao': 'Doze horas de filmes clássicos restaurados em tela grande.',
        'local': 'Cine Theatro Central, Juiz de Fora - MG',
        'dias_evento': 25, 'dias_fim_vendas': 24, 'status': Evento.Status.CANCELADO,
        'tipos': [
            ('Passe completo', 'Acesso a todas as sessões.', '70.00', 120, 2, True),
        ],
    },
    {
        'titulo': 'Arraiá da Cidade',
        'descricao': 'Quadrilha, comidas típicas e forró pé de serra.',
        'local': 'Parque Municipal, Campina Grande - PB',
        'dias_evento': -170, 'dias_fim_vendas': -171, 'status': Evento.Status.ENCERRADO,
        'tipos': [
            ('Entrada', 'Acesso ao arraiá.', '30.00', 0, 4, True),
        ],
    },
]

# (username, nome completo, e-mail, telefone)
COMPRADORES = [
    ('ana.souza', 'Ana Clara Souza', 'ana.souza@exemplo.com', '11987654321'),
    ('bruno.lima', 'Bruno Henrique Lima', 'bruno.lima@exemplo.com', '21998761234'),
    ('carla.mendes', 'Carla Mendes Ribeiro', 'carla.mendes@exemplo.com', '31991234567'),
    ('diego.alves', 'Diego Alves Pereira', 'diego.alves@exemplo.com', '71988887777'),
    ('elisa.rocha', 'Elisa Rocha Martins', 'elisa.rocha@exemplo.com', '81996543210'),
    ('felipe.costa', 'Felipe Costa Nunes', 'felipe.costa@exemplo.com', '61993332211'),
]


def gerar_cpf(rng):
    """Gera um CPF fictício com dígitos verificadores válidos (somente números)."""
    numeros = [rng.randint(0, 9) for _ in range(9)]
    for tamanho in (9, 10):
        soma = sum(n * peso for n, peso in zip(numeros, range(tamanho + 1, 1, -1)))
        digito = (soma * 10) % 11
        numeros.append(0 if digito == 10 else digito)
    return ''.join(map(str, numeros))


class Command(BaseCommand):
    help = 'Popula o banco com eventos, tipos de ingresso, compradores e pedidos fictícios.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limpar', action='store_true',
            help='Remove os dados fictícios criados por este comando antes de recriá-los.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options['limpar']:
            self.limpar()

        rng = random.Random(42)  # semente fixa: os mesmos dados a cada execução
        agora = timezone.now().replace(hour=20, minute=0, second=0, microsecond=0)

        eventos_criados = 0
        for dados in EVENTOS:
            evento, criado = Evento.objects.get_or_create(
                titulo=dados['titulo'],
                defaults={
                    'descricao': dados['descricao'],
                    'local': dados['local'],
                    'data_evento': agora + timedelta(days=dados['dias_evento']),
                    'data_fim_vendas': agora + timedelta(days=dados['dias_fim_vendas']),
                    'status': dados['status'],
                },
            )
            if not criado:
                continue
            eventos_criados += 1
            for nome, descricao, preco, estoque, limite, ativo in dados['tipos']:
                TipoIngresso.objects.create(
                    evento=evento, nome=nome, descricao=descricao, preco=Decimal(preco),
                    estoque=estoque, limite_por_comprador=limite, ativo=ativo,
                )

        compradores = []
        for username, nome, email, telefone in COMPRADORES:
            user, criado = User.objects.get_or_create(username=username, defaults={'email': email})
            if criado:
                user.set_password(SENHA_PADRAO)
                user.save()
            comprador, _ = Comprador.objects.get_or_create(
                user=user,
                defaults={'nome_completo': nome, 'cpf': gerar_cpf(rng), 'telefone': telefone},
            )
            compradores.append(comprador)

        pedidos_criados = self.criar_pedidos(rng, compradores, agora)

        self.stdout.write(self.style.SUCCESS(
            f'{eventos_criados} eventos novos, {len(compradores)} compradores '
            f'e {pedidos_criados} pedidos novos.'
        ))
        self.stdout.write(f'Senha dos compradores: {SENHA_PADRAO}')

    def limpar(self):
        """Apaga apenas os registros criados por este comando (identificados por título e username)."""
        titulos = [dados['titulo'] for dados in EVENTOS]
        usernames = [username for username, *_ in COMPRADORES]
        # Pedidos primeiro: ItemPedido protege TipoIngresso contra exclusão.
        Pedido.objects.filter(evento__titulo__in=titulos).delete()
        Pedido.objects.filter(comprador__user__username__in=usernames).delete()
        Evento.objects.filter(titulo__in=titulos).delete()
        User.objects.filter(username__in=usernames).delete()
        self.stdout.write('Dados fictícios anteriores removidos.')

    def criar_pedidos(self, rng, compradores, agora):
        """Cria pedidos fictícios, descontando o estoque. Não faz nada se eles já existirem."""
        if Pedido.objects.filter(comprador__in=compradores).exists():
            return 0

        eventos_a_venda = [
            evento
            for evento in Evento.objects.filter(status=Evento.Status.PUBLICADO, data_fim_vendas__gt=agora)
            if evento.tipoingresso_set.filter(ativo=True, estoque__gt=0).exists()
        ]
        status_possiveis = [Pedido.Status.PAGO] * 3 + [Pedido.Status.PENDENTE, Pedido.Status.CANCELADO]
        total = 0

        for comprador in compradores:
            for evento in rng.sample(eventos_a_venda, k=min(2, len(eventos_a_venda))):
                tipos = list(evento.tipoingresso_set.filter(ativo=True, estoque__gt=0))
                status = rng.choice(status_possiveis)
                criado_ha = timedelta(days=rng.randint(1, 20), hours=rng.randint(0, 23))
                pedido = Pedido.objects.create(
                    comprador=comprador, evento=evento, status=status, valor_total=Decimal('0'),
                    pago_em=agora - criado_ha if status == Pedido.Status.PAGO else None,
                )

                valor_total = Decimal('0')
                for tipo in rng.sample(tipos, k=rng.randint(1, len(tipos))):
                    quantidade = rng.randint(1, min(tipo.limite_por_comprador, tipo.estoque))
                    ItemPedido.objects.create(
                        pedido=pedido, tipo_ingresso=tipo,
                        quantidade=quantidade, preco_unitario=tipo.preco,
                    )
                    valor_total += tipo.preco * quantidade
                    if status != Pedido.Status.CANCELADO:
                        tipo.estoque -= quantidade
                        tipo.save(update_fields=['estoque'])
                    if status == Pedido.Status.PAGO:
                        for _ in range(quantidade):
                            Ingresso.objects.create(pedido=pedido, tipo_ingresso=tipo)

                pedido.valor_total = valor_total
                pedido.save(update_fields=['valor_total'])
                total += 1
        return total
