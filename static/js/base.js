




function expandir(id) {
    const opcoes = document.getElementById(id);

    if (!opcoes) return;

    const estaAberto = opcoes.style.display === "flex";

    if (estaAberto) {
        opcoes.style.display = "none";
        localStorage.setItem(id, "fechado");
    } else {
        opcoes.style.display = "flex";
        localStorage.setItem(id, "aberto");
    }
}


document.addEventListener("DOMContentLoaded", function () {

    // Restaurar o estado dos submenus
    const submenus = ["opcoes1", "opcoes_supervisor"];

    submenus.forEach(id => {
        const submenu = document.getElementById(id);

        if (!submenu) return;

        const estadoSalvo = localStorage.getItem(id);

        // Se nunca foi aberto, começa fechado
        if (estadoSalvo === "aberto") {
            submenu.style.display = "flex";
        } else {
            submenu.style.display = "none";
        }
    });

});



// Controle da barra lateral
document.addEventListener("DOMContentLoaded", function () {
    const layout = document.querySelector(".layout");
    const sidebar = document.querySelector("header");
    const botao = document.getElementById("toggle-sidebar");
    const imagem = document.getElementById("arrow-sidebar");

    // Recupera o estado salvo
    let recolhida = localStorage.getItem("sidebar_recolhida") === "true";

    

    function atualizarSidebar() {
        layout.classList.toggle("sidebar-recolhida", recolhida);

        imagem.src = recolhida
            ? "/static/img/arrow_right.svg"
            : "/static/img/arrow_left.svg";

        imagem.alt = recolhida
            ? "Expandir menu"
            : "Recolher menu";

        botao.style.left = recolhida ? "10px" : "280px";

        document.documentElement.classList.remove(
            "sidebar-inicial-recolhida"
        );
    }

    botao.addEventListener("click", function () {
        recolhida = !recolhida;

        localStorage.setItem("sidebar_recolhida", recolhida);

        atualizarSidebar();
    });

    atualizarSidebar();

    window.addEventListener("resize", atualizarSidebar);
});



// Destacar o subitem da página atual
const subitens = document.querySelectorAll(
    "#opcoes1 a, #opcoes_supervisor a"
);

const caminhoAtual = window.location.pathname;

subitens.forEach(link => {
    const caminhoLink = new URL(link.href).pathname;

    if (caminhoLink === caminhoAtual) {
        link.classList.add("item-selecionado");
    }
});