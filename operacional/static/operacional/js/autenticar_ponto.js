const config = document.getElementById('config').dataset;
const statusMsg = document.getElementById('status-mensagem');

function registrarPonto(lat, lon) {
    statusMsg.innerText = "Registrando ponto...";

    fetch(config.apiUrl, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': config.csrf
        },
        body: JSON.stringify({
            token: config.token,
            matricula: config.matricula,
            latitude: lat,
            longitude: lon
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.sucesso) {
            statusMsg.style.color = 'green';
            statusMsg.innerHTML = `${data.mensagem}<br><small>Redirecionando...</small>`;
            setTimeout(() => window.location.href = config.redirectUrl, 2000);
        } else {
            statusMsg.style.color = 'red';
            statusMsg.innerText = "" + data.mensagem;
        }
    })
    .catch(() => {
        statusMsg.style.color = 'red';
        statusMsg.innerText = "Erro de conexão com o servidor.";
    });
}

document.addEventListener('DOMContentLoaded', () => {
    if (!navigator.geolocation) {
        statusMsg.style.color = 'red';
        statusMsg.innerText = "Seu navegador não suporta geolocalização.";
        return;
    }

    navigator.geolocation.getCurrentPosition(
        (pos) => registrarPonto(pos.coords.latitude, pos.coords.longitude),
        (err) => {
            statusMsg.style.color = 'red';
            if (err.code === err.PERMISSION_DENIED) {
                statusMsg.innerText = "GPS negado. Permita o acesso à localização.";
            } else {
                statusMsg.innerText = "Não foi possível obter sua localização.";
            }
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
});