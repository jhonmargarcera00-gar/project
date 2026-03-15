const $ = e => document.querySelector(e);

/* ===== ADMIN WIDGET INITIALIZATION (minimal) ===== */
document.addEventListener("DOMContentLoaded", () => {
  const btn = $("#catBtn");
  const panel = $("#catPanel");

  if (btn && panel) {
    btn.onclick = (e) => {
      e.stopPropagation();
      panel.classList.toggle("show");
      btn.classList.toggle("active");
    };

    document.addEventListener("click", () => {
      panel.classList.remove("show");
      btn.classList.remove("active");
    });

    panel.addEventListener("click", (e) => e.stopPropagation());
  }

  // Safe add-to-cart binding: only call available functions
  document.querySelectorAll(".add-to-cart-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const id = parseInt(btn.getAttribute("data-id"));
      const name = btn.getAttribute("data-name");
      const price = parseFloat(btn.getAttribute("data-price"));
      const image = btn.getAttribute("data-image") || '';

      if (typeof window.addToCart === 'function') {
        window.addToCart(id, name, price);
      } else if (typeof window.addToCartLocal === 'function') {
        window.addToCartLocal(id, name, null, price, 1, image);
      }
    });
  });

  loadTheme();
});

/* ===== THEME MANAGEMENT ===== */
function toggleTheme() {
  document.body.style.filter = document.body.style.filter === 'invert(1)' ? 'none' : 'invert(1)';
  localStorage.setItem('theme', document.body.style.filter);
}

function loadTheme() {
  const savedTheme = localStorage.getItem('theme');
  if (savedTheme) document.body.style.filter = savedTheme;
}

/* ===== LOGOUT ===== */
function logout() {
  if (confirm('Are you sure you want to logout?')) {
    // perform server-side logout and land on user login
    window.location.href = '/logout';
  }
}

/* ===== ADMIN NAV HELPERS ===== */
function goToDashboard() { window.location.href = '/admin/dashboard'; }
function goToOrder() { window.location.href = '/admin/order'; }
function goToMessage() { window.location.href = '/admin/messages'; }
function goToCategories() { window.location.href = '/admin/categories'; }
function goToProducts() { window.location.href = '/admin/products'; }

