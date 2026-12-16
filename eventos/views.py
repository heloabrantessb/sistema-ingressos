from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from .models import Evento, Ingresso, Pedido, TipoIngresso


def home(request):
    return redirect('index')

def index(request):
    if request.user.is_staff:
        eventos = Evento.objects.order_by('data_evento')
    else:
        eventos = Evento.objects.order_by('data_evento').filter(status='publicado')
        
    return render(request, 'eventos/index.html', {'eventos': eventos})

def detalhe_evento(request, evento_id):
    evento = Evento.objects.get(id=evento_id)
    tipo_ingressos = TipoIngresso.objects.filter(evento=evento)
    context = {    
        'evento': evento,
        'tipos_ingresso': tipo_ingressos,
    }
    return render(request, 'eventos/detalhes_evento.html', context)

@login_required
def meus_ingressos(request):
    comprador = getattr(request.user, 'comprador', None)
    agora = timezone.now()
    anteriores = request.GET.get('periodo') == 'anteriores'

    ingressos = Ingresso.objects.none()
    if comprador is not None:
        ingressos = Ingresso.objects.filter(
            pedido__comprador=comprador,
            pedido__status=Pedido.Status.PAGO,
        ).select_related('pedido__evento', 'tipo_ingresso')

    proximos = ingressos.filter(pedido__evento__data_evento__gte=agora)
    passados = ingressos.filter(pedido__evento__data_evento__lt=agora)

    context = {
        'comprador': comprador,
        'anteriores': anteriores,
        'ingressos': (
            passados.order_by('-pedido__evento__data_evento')
            if anteriores
            else proximos.order_by('pedido__evento__data_evento')
        ),
        'total_proximos': proximos.count(),
        'total_anteriores': passados.count(),
    }
    return render(request, 'eventos/meus_ingressos.html', context)

# @login_required
# def iniciar_compra(request, evento_id):
#     #se houver escolha de tipo de ingresso
#         #verificar se está tudo certo
#         #mandar para a página de 