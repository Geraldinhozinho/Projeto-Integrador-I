// VARIÁVEIS GLOBAIS
let html5QrCode;
let isScanning = false;
let tipoRegistroAtual = 'entrada';

// Variáveis de geolocalização
let userLat = null;
let userLon = null;

// Coordenadas do IFRN Campus Pau dos Ferros
const IFRN_LAT = -6.146033783335836;
const IFRN_LON = -38.204406642013566;
const MAX_DISTANCIA_KM = 5.0;


// FUNÇÕES DE GEOLOCALIZAÇÃO
function calcularDistanciaKm(lat1, lon1, lat2, lon2) {
    const R = 6371; 
    const dLat = (lat2 - lat1) * (Math.PI / 180);
    const dLon = (lon2 - lon1) * (Math.PI / 180);
    const a = 
        Math.sin(dLat / 2) * Math.sin(dLat / 2) +
        Math.cos(lat1 * (Math.PI / 180)) * Math.cos(lat2 * (Math.PI / 180)) * 
        Math.sin(dLon / 2) * Math.sin(dLon / 2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    return R * c;
}

function verificarLocalizacao() {
    const btnQr = document.getElementById('btn-escanear-qr');
    const btnManual = document.getElementById('btn-registrar-frequencia');
    const msgLoc = document.getElementById('msg-localizacao');
    const msgTexto = document.getElementById('msg-localizacao-texto');

    if (!btnQr) return; 

    const diaConcluido = btnQr.dataset.diaConcluido === 'true';

    if (!navigator.geolocation) {
        if (msgLoc && msgTexto) {
            msgLoc.style.display = 'block';
            msgTexto.textContent = "Seu navegador não suporta geolocalização.";
        }
        btnQr.style.display = 'none';
        if (btnManual && !diaConcluido) btnManual.disabled = false;
        return;
    }

    if (msgLoc && msgTexto) {
        msgLoc.style.display = 'block';
        msgTexto.textContent = "Obtendo sua localização...";
    }

    navigator.geolocation.getCurrentPosition(
        (position) => {
            userLat = position.coords.latitude;
            userLon = position.coords.longitude;
            
            const distancia = calcularDistanciaKm(userLat, userLon, IFRN_LAT, IFRN_LON);

            if (distancia <= MAX_DISTANCIA_KM) {
                // ESTÁ NO CAMPUS: mostra o scanner
                btnQr.style.display = 'block';
                if (msgLoc) msgLoc.style.display = 'none';

                // Se o dia já foi concluído, desabilita o scanner
                if (diaConcluido) {
                    btnQr.disabled = true;
                    btnQr.style.opacity = '0.6';
                    btnQr.style.cursor = 'not-allowed';
                    btnQr.title = "Registros de hoje já foram concluídos.";
                } else {
                    btnQr.disabled = false;
                    btnQr.style.opacity = '1';
                    btnQr.style.cursor = 'pointer';
                    btnQr.title = "";
                }

                // Manual sempre bloqueado no campus
                if (btnManual) {
                    btnManual.disabled = true;
                    btnManual.style.opacity = '0.6';
                    btnManual.style.cursor = 'not-allowed';
                    btnManual.title = "Você está no campus. Use o scanner QR Code.";
                }
            } else {
                // FORA DO CAMPUS: esconde scanner, libera manual
                btnQr.style.display = 'none';
                if (msgLoc && msgTexto) {
                    msgLoc.style.display = 'block';
                    msgTexto.innerHTML = `Você está a <strong>${distancia.toFixed(1)}km</strong> do campus. O scanner foi desativado.`;
                }
                if (btnManual && !diaConcluido) {
                    btnManual.disabled = false;
                    btnManual.style.opacity = '1';
                    btnManual.style.cursor = 'pointer';
                    btnManual.title = "";
                }
            }
        },
        (error) => {
            console.error("Erro ao obter localização:", error);
            btnQr.style.display = 'none';
            if (btnManual && !diaConcluido) btnManual.disabled = false;
            
            if (msgLoc && msgTexto) {
                msgLoc.style.display = 'block';
                if (error.code === error.PERMISSION_DENIED) {
                    msgTexto.innerHTML = "<strong>Permissão negada:</strong> O scanner foi desativado. Você pode usar o registro manual.";
                } else {
                    msgTexto.textContent = "Não foi possível obter sua localização. O registro manual está disponível.";
                }
            }
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
}


// RELÓGIO (CORRIGIDO - agora funciona!)
function atualizarRelogio() {
    const horaDisplay = document.getElementById('relogio-persistente');
    if (horaDisplay) {
        const agora = new Date();
        horaDisplay.textContent = agora.toLocaleTimeString('pt-BR', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
    }
}


// MODAL DE REGISTRO MANUAL
function abrirModalRegistro() {
    const btn = document.getElementById('btn-registrar-frequencia');
    
    if (!btn) {
        alert('Erro: Botão não encontrado');
        return;
    }
    
    const statusAtual = btn.dataset.statusAtual; 
    const tipoRegistro = (statusAtual === 'EM_ABERTO') ? 'saida' : 'entrada';
    
    abrirModalConfirmacao(tipoRegistro);
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}
function abrirModalConfirmacao(tipo) {
    tipoRegistroAtual = tipo;
    const agora = new Date();
    
    const dataFormatada = agora.toLocaleDateString('pt-BR', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
    });
    
    const horaFormatada = agora.toLocaleTimeString('pt-BR', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
    
    const dataEl = document.getElementById('data-registro');
    const horaEl = document.getElementById('hora-registro');
    const tipoEl = document.getElementById('tipo-registro');
    
    if (dataEl) dataEl.textContent = dataFormatada;
    if (horaEl) horaEl.textContent = horaFormatada;
    if (tipoEl) tipoEl.textContent = tipo === 'entrada' ? 'Entrada' : 'Saída';
    
    const modal = document.getElementById('modal-confirmacao');
    if (modal) {
        modal.style.display = 'flex';
    }
}

function fecharModalConfirmacao() {
    const modal = document.getElementById('modal-confirmacao');
    if (modal) {
        modal.style.display = 'none';
    }
}

function confirmarRegistro() {
    fecharModalConfirmacao();
    
    const modalConcluido = document.getElementById('modal-concluido');
    if (modalConcluido) {
        modalConcluido.style.display = 'flex';
    }
    
    const btn = document.getElementById('btn-registrar-frequencia');
    if (!btn) {
        alert('Erro: Botão não encontrado');
        return;
    }
    
    const csrfToken = getCookie('csrftoken');
    if (!csrfToken) {
        alert('Erro: Token CSRF não encontrado. Recarregue a página.');
        return;
    }

    const form = document.createElement('form');
    form.method = 'post';
    form.style.display = 'none';
    
    form.action = (tipoRegistroAtual === 'entrada') 
        ? btn.dataset.urlEntrada 
        : btn.dataset.urlSaida;
    
    const csrfInput = document.createElement('input');
    csrfInput.type = 'hidden';
    csrfInput.name = 'csrfmiddlewaretoken';
    csrfInput.value = csrfToken;
    form.appendChild(csrfInput);
    
    document.body.appendChild(form);
    form.submit();
}


// SCANNER QR CODE
function abrirScanner() {
    const modal = document.getElementById('scanner-modal');
    if (modal) {
        modal.style.display = 'flex';
    }
    iniciarCamera();
}

function fecharScanner() {
    const modal = document.getElementById('scanner-modal');
    if (modal) {
        modal.style.display = 'none';
    }
    
    if (html5QrCode) {
        html5QrCode.stop().catch(function(err) {
            console.log(err);
        });
    }
    
    const feedback = document.getElementById('scanner-feedback');
    const matriculaInput = document.getElementById('matricula-input');
    
    if (feedback) feedback.innerText = '';
    if (matriculaInput) matriculaInput.value = '';
    
    isScanning = false;
}

function iniciarCamera() {
    if (isScanning) return;
    isScanning = true;
    
    html5QrCode = new Html5Qrcode('reader');
    
    html5QrCode.start(
        { facingMode: 'environment' }, 
        { fps: 10, qrbox: { width: 250, height: 250 } },
        onScanSuccess,
        function() {} 
    ).catch(function(err) {
        const feedback = document.getElementById('scanner-feedback');
        if (feedback) {
            feedback.innerText = 'Erro ao acessar câmera. Verifique as permissões.';
            feedback.style.color = 'red';
        }
        isScanning = false;
    });
}

async function onScanSuccess(decodedText) {
    if (!isScanning) return;
    isScanning = false;
    
    const matriculaInput = document.getElementById('matricula-input');
    const feedback = document.getElementById('scanner-feedback');
    
    const btnQr = document.querySelector('.btn-escanear-qr');
    const matricula = btnQr ? btnQr.dataset.matricula : (matriculaInput ? matriculaInput.value.trim() : '');
    
    if (!matricula) {
        if (feedback) {
            feedback.innerText = 'Matrícula não identificada. Faça login novamente.';
            feedback.style.color = 'red';
        }
        isScanning = true;
        return;
    }

    if (feedback) {
        feedback.innerText = 'Processando...';
        feedback.style.color = 'blue';
    }

    try {
        const apiUrl = btnQr ? btnQr.dataset.apiUrl : '/clockif/api/registrar-ponto-qr/';

        const response = await fetch(apiUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value
            },
            body: JSON.stringify({ 
                token: decodedText, 
                matricula: matricula,
                latitude: userLat,
                longitude: userLon
            })
        });

        const data = await response.json();

        if (data.sucesso) {
            if (feedback) {
                feedback.innerText = 'Sucesso: ' + data.mensagem;
                feedback.style.color = 'green';
            }
            html5QrCode.stop();
            setTimeout(function() {
                window.location.href = window.location.href + '?t=' + new Date().getTime();
            }, 1500);
        } else {
            if (feedback) {
                feedback.innerText = 'Erro: ' + data.mensagem;
                feedback.style.color = 'red';
            }
            isScanning = true; 
        }
    } catch (error) {
        if (feedback) {
            feedback.innerText = 'Erro de conexão com o servidor.';
            feedback.style.color = 'red';
        }
        isScanning = true;
    }
}


// INICIALIZAÇÃO (CORRIGIDO - ordem certa!)
document.addEventListener('DOMContentLoaded', function () {
    atualizarRelogio();
    setInterval(atualizarRelogio, 1000);
    verificarLocalizacao();
});