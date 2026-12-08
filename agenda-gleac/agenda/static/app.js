// Agenda das Lojas — GLEAC. Comportamento leve das telas (sem dependências).
(function () {
  "use strict";

  // Confirmação antes de ações destrutivas (formulário inteiro ou um botão)
  document.querySelectorAll("form[data-confirmar]").forEach((form) => {
    form.addEventListener("submit", (e) => { if (!confirm(form.dataset.confirmar)) e.preventDefault(); });
  });
  document.querySelectorAll("button[data-confirmar]").forEach((b) => {
    b.addEventListener("click", (e) => { if (!confirm(b.dataset.confirmar)) { e.preventDefault(); e.stopImmediatePropagation(); } });
  });

  document.querySelectorAll("[data-maiusculas]").forEach((el) => { el.style.textTransform = "uppercase"; });

  // Mostrar/ocultar a senha digitada
  document.querySelectorAll("[data-mostrar-senha]").forEach((chk) => {
    chk.addEventListener("change", () => {
      chk.form.querySelectorAll('input[type="password"], input[data-senha]').forEach((el) => {
        el.dataset.senha = "1";
        el.type = chk.checked ? "text" : "password";
      });
    });
  });

  // Evita envio duplicado por toque duplo
  document.querySelectorAll("form[data-uma-vez]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (e.defaultPrevented) return;
      if (form.dataset.enviando) { e.preventDefault(); return; }
      form.dataset.enviando = "1";
      const botoes = [...form.querySelectorAll('button[type="submit"]')];
      setTimeout(() => botoes.forEach((b) => {
        if (b.disabled) return;
        b.dataset.texto = b.innerHTML;
        b.disabled = true;
        if (b.classList.contains("bloco")) b.textContent = "Salvando…";
      }), 0);
      setTimeout(() => liberar(form), 5000);
    });
  });
  function liberar(form) {
    delete form.dataset.enviando;
    form.querySelectorAll('button[type="submit"][data-texto]').forEach((b) => {
      b.disabled = false;
      b.innerHTML = b.dataset.texto;
      delete b.dataset.texto;
    });
  }
  window.addEventListener("pageshow", () => document.querySelectorAll("form[data-uma-vez]").forEach(liberar));

  // Agenda pública: mostra o mês atual
  document.querySelector("[data-rolar]")?.scrollIntoView({ block: "start" });

  // ---------- calendário da Loja ----------
  const cal = document.querySelector("form.calendario");
  if (!cal) return;

  // Ao escolher a data, já avisa se está livre no Vale e se há risco na expedição dos placets (R7)
  const url = cal.dataset.disponibilidade;
  const checar = async (input) => {
    const status = input.parentElement.querySelector(".status-data");
    if (!status) return;
    status.className = "status-data";
    status.textContent = "";
    if (!input.value) return;
    const params = new URLSearchParams({ data: input.value });
    if (input.dataset.ignorar) params.set("ignorar", input.dataset.ignorar);
    try {
      const r = await fetch(`${url}&${params}`, { headers: { Accept: "application/json" } });
      const j = await r.json();
      status.classList.add(j.livre ? "livre" : "ocupada");
      status.textContent = (j.livre ? "✅ " : "❌ ") + j.mensagem;
      if (j.livre && j.placet && input.hasAttribute("data-placet")) {
        const p = document.createElement("span");
        p.className = "placet";
        p.textContent = "⚠️ Menos de 15 dias: risco na expedição dos placets. O registro é permitido.";
        status.appendChild(p);
      }
    } catch (_) { /* sem conexão: a validação final é feita ao salvar */ }
  };
  cal.querySelectorAll("input[data-checar]").forEach((input) => {
    input.addEventListener("change", () => checar(input));
  });

  // 1ª rodada: alerta antes de salvar se o calendário estiver sem algum tipo de evento (R8)
  if (cal.hasAttribute("data-checar-faltando")) {
    cal.addEventListener("submit", (e) => {
      if (e.submitter && e.submitter.hasAttribute("formaction")) return;   // botão Excluir
      const confirmado = cal.querySelector("[data-confirmado]");
      if (confirmado.value === "1" || e.submitter?.name === "confirmado") return;
      const faltando = [...cal.querySelectorAll("[data-secao]")]
        .filter((s) => !s.hasAttribute("data-tem-registro") &&
          ![...s.querySelectorAll('input[type="date"]')].some((i) => i.value))
        .map((s) => s.dataset.secao);
      const algumaData = [...cal.querySelectorAll('input[type="date"]:not(:disabled)')].some((i) => i.value);
      if (!faltando.length || !algumaData) return;
      const msg = "Sua Loja está cadastrando o calendário da 1ª rodada sem:\n\n• " + faltando.join("\n• ") +
        "\n\nEnquanto a 1ª rodada estiver aberta, você ainda poderá incluir essas datas.\nDeseja salvar assim?";
      if (confirm(msg)) confirmado.value = "1";
      else e.preventDefault();
    }, true);
  }
})();
