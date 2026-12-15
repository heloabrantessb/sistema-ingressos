import uuid

from django.contrib.auth.models import User
from django.db import models


class Evento(models.Model):

    class Status(models.TextChoices):
        PUBLICADO = 'publicado'
        CANCELADO = 'cancelado'
        ENCERRADO = 'encerrado'

    titulo = models.CharField(max_length=200)
    descricao = models.TextField()
    local = models.CharField(max_length=200)
    data_evento = models.DateTimeField()
    data_fim_vendas = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PUBLICADO)
    criado_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.titulo

    def valor_minimo(self):
        tipo_ingressos = TipoIngresso.objects.filter(evento=self.id)
        if tipo_ingressos.exists():
            return tipo_ingressos.aggregate(models.Min('preco'))['preco__min']
        return None
    
    def ingressos_disponiveis(self):
        tipo_ingressos = TipoIngresso.objects.filter(evento=self.id)
        soma = tipo_ingressos.aggregate(models.Sum('estoque'))['estoque__sum']
        if soma is None:
            return 0
        return soma


class TipoIngresso(models.Model):   
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE)
    nome = models.CharField(max_length=100)
    descricao = models.TextField()
    preco = models.DecimalField(max_digits=10, decimal_places=2)
    limite_por_comprador = models.PositiveIntegerField(default=2)
    estoque = models.PositiveIntegerField()
    ativo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nome} - {self.evento.titulo}"
    
class Comprador(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='comprador')
    nome_completo = models.CharField(max_length=100)
    cpf = models.CharField(max_length=14, unique=True)
    telefone = models.CharField(max_length=11, null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.nome_completo} - {self.user.username}"

class Pedido(models.Model):

    class Status(models.TextChoices):
        PENDENTE = 'pendente'
        PAGO = 'pago'
        CANCELADO = 'cancelado'

    comprador = models.ForeignKey(Comprador, on_delete=models.CASCADE)
    evento = models.ForeignKey(Evento, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=Status.choices)
    valor_total = models.DecimalField(max_digits=10, decimal_places=2)
    data_criacao = models.DateTimeField(auto_now_add=True)
    pago_em = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Pedido {self.id} - {self.comprador.nome_completo}"

class Ingresso(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE)
    tipo_ingresso = models.ForeignKey(TipoIngresso, on_delete=models.CASCADE)
    codigo_validacao = models.UUIDField(unique=True, default=uuid.uuid4)
    emitido_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Ingresso para {self.pedido.evento.titulo} - Comprador: {self.pedido.comprador.nome_completo}"

class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='itens')
    tipo_ingresso = models.ForeignKey(TipoIngresso, on_delete=models.PROTECT)
    quantidade = models.PositiveIntegerField()
    preco_unitario = models.DecimalField(max_digits=10, decimal_places=2)
