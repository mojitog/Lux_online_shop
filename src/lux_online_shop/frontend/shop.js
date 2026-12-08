const find = (selector) => document.querySelector(selector);
const loginForm = find("#login");
const signupForm = find("#signup");
const itemForm = find("#item-form");
const photoFile = itemForm.elements.photo_file;
const photoUrl = itemForm.elements.photo;
const photoHelp = find("#photo-help");
const catalog = find("#catalog");
const manager = find("#manage");
const checkout = find("#checkout");
const notification = find("#notification");
const receipt = find("#receipt");

let token = sessionStorage.getItem("shop-token");
let user = null;
let products = [];
let cart = [];
let editing = null;
let working = false;
let noticeTimer;

function notify(message, error = false) {
  notification.textContent = message;
  notification.classList.toggle("error", error);
  notification.hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { notification.hidden = true; }, 6500);
}

function clearSession() {
  token = null;
  user = null;
  cart = [];
  receipt.hidden = true;
  sessionStorage.removeItem("shop-token");
  renderAccount();
  renderCart();
}

async function request(path, { method = "GET", json, form, authenticated = false } = {}) {
  const headers = {};
  if (authenticated) headers.Authorization = `Bearer ${token}`;
  if (json !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    method,
    headers,
    body: json === undefined ? form : JSON.stringify(json),
  });
  if (response.status === 204) return;
  const payload = await response.json();
  if (!response.ok) {
    if (authenticated && response.status === 401) {
      clearSession();
      throw new Error("Please sign in again.");
    }
    const detail = payload.detail;
    const message = Array.isArray(detail)
      ? detail.map((error) => `${error.loc.at(-1)}: ${error.msg}`).join(" ")
      : detail;
    throw new Error(message || "The request could not be completed.");
  }
  return payload;
}

function runAction(button, action) {
  return async (event) => {
    event.preventDefault();
    if (working) return;
    working = true;
    button.disabled = true;
    try {
      await action();
    } catch (error) {
      notify(error.message, true);
    } finally {
      working = false;
      button.disabled = false;
    }
  };
}

function makeButton(label) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secondary";
  button.textContent = label;
  return button;
}

function renderProduct(product) {
  const card = find("#product-template").content.firstElementChild.cloneNode(true);
  const image = card.querySelector("img");
  image.addEventListener("load", () => { image.classList.add("loaded"); });
  image.src = product.photo;
  card.querySelector("h2").textContent = product.name;
  card.querySelector(".price").textContent = `${product.currency} ${product.price}`;
  card.querySelector(".description").textContent = product.description;
  card.querySelector(".stock").textContent = product.stock ? `${product.stock} in stock` : "Out of stock";

  const form = card.querySelector("form");
  const quantity = form.elements.quantity;
  const button = form.querySelector("button");
  quantity.max = product.stock;
  form.hidden = product.stock === 0;
  form.addEventListener("submit", runAction(button, async () => {
    if (!user) {
      find("#account").scrollIntoView();
      loginForm.elements.username.focus();
      notify("Sign in to add items to your cart.");
      return;
    }
    await request(`/users/${user.id}/cart/items`, {
      method: "POST",
      json: { item_id: product.id, quantity: quantity.valueAsNumber },
      authenticated: true,
    });
    receipt.hidden = true;
    await Promise.all([loadProducts(), loadCart()]);
    notify(`Added ${product.name} to your cart.`);
  }));
  return card;
}

function emptyCatalog(message, showManage) {
  const panel = document.createElement("div");
  panel.className = "panel empty";
  const text = document.createElement("p");
  text.textContent = message;
  panel.append(text);
  if (showManage) {
    const add = makeButton("Add a product");
    add.addEventListener("click", () => {
      manager.open = true;
      itemForm.elements.name.focus();
    });
    panel.append(add);
  }
  catalog.replaceChildren(panel);
}

async function loadProducts() {
  try {
    products = await request("/items");
    if (products.length) catalog.replaceChildren(...products.map(renderProduct));
    else emptyCatalog("No products have been added yet.", true);
    find("#manage-items").replaceChildren(...products.map(renderManagementItem));
  } catch (error) {
    emptyCatalog("Products could not be loaded.", false);
    throw error;
  } finally {
    catalog.setAttribute("aria-busy", "false");
  }
}

function renderAccount() {
  find("#signed-in").hidden = !user;
  find("#signed-out").hidden = Boolean(user);
  find("#account-name").textContent = user ? `${user.name} ${user.lastname}` : "";
}

function renderCart() {
  const list = find("#cart-lines");
  const message = find("#cart-message");
  list.replaceChildren(...cart.map((item) => {
    const line = document.createElement("li");
    const name = document.createElement("strong");
    const details = document.createElement("span");
    name.textContent = item.name;
    details.textContent = `${item.quantity} × ${item.currency} ${item.price}`;
    line.append(name, details);
    return line;
  }));
  find("#cart-count").textContent = cart.reduce((total, item) => total + item.quantity, 0);
  message.textContent = user ? "Your cart is empty." : "Sign in to add items to your cart.";
  message.hidden = cart.length > 0;
  list.hidden = cart.length === 0;
  checkout.hidden = cart.length === 0;
}

async function loadCart() {
  cart = await request(`/users/${user.id}/cart/items`, { authenticated: true });
  renderCart();
}

async function loadAccount() {
  user = await request("/users/me", { authenticated: true });
  renderAccount();
  await loadCart();
}

loginForm.addEventListener("submit", runAction(loginForm.querySelector("button"), async () => {
  const form = new URLSearchParams(new FormData(loginForm));
  form.set("grant_type", "password");
  const result = await request("/token", { method: "POST", form });
  token = result.access_token;
  sessionStorage.setItem("shop-token", token);
  loginForm.reset();
  await loadAccount();
}));

signupForm.addEventListener("submit", runAction(signupForm.querySelector("button"), async () => {
  const json = Object.fromEntries(new FormData(signupForm));
  await request("/users", { method: "POST", json });
  signupForm.reset();
  find("#registration").open = false;
  loginForm.elements.username.value = json.email;
  loginForm.elements.password.focus();
  notify("Account created. Sign in to start shopping.");
}));

const signOut = find("#sign-out");
signOut.addEventListener("click", runAction(signOut, async () => { clearSession(); }));

checkout.addEventListener("click", runAction(checkout, async () => {
  const order = await request(`/users/${user.id}/cart/checkout`, {
    method: "POST",
    authenticated: true,
  });
  cart = [];
  renderCart();
  receipt.textContent = `Order #${order.id} confirmed.`;
  receipt.hidden = false;
}));

function resetEditor() {
  editing = null;
  itemForm.reset();
  updatePhotoControls();
  find("#editor-heading").textContent = "Add an item";
  find("#cancel-edit").hidden = true;
}

function updatePhotoControls() {
  photoUrl.disabled = photoFile.files.length > 0;
  photoHelp.textContent = editing?.photo.startsWith("/")
    ? "Choose a new file to replace the current photo. JPEG, PNG, or WebP up to 5 MB."
    : "JPEG, PNG, or WebP up to 5 MB.";
}

function renderManagementItem(product) {
  const row = document.createElement("li");
  const label = document.createElement("span");
  label.textContent = product.name;
  const actions = document.createElement("div");
  actions.className = "actions";
  const edit = makeButton("Edit");
  edit.addEventListener("click", () => {
    editing = product;
    for (const field of ["name", "price", "currency", "stock", "description"]) {
      itemForm.elements[field].value = product[field];
    }
    photoFile.value = "";
    photoUrl.value = product.photo.startsWith("/") ? "" : product.photo;
    updatePhotoControls();
    find("#editor-heading").textContent = "Edit item";
    find("#cancel-edit").hidden = false;
    itemForm.elements.name.focus();
  });
  const remove = makeButton("Delete");
  remove.addEventListener("click", runAction(remove, async () => {
    if (!window.confirm(`Delete ${product.name} from the catalog?`)) return;
    await request(`/items/${product.id}`, { method: "DELETE" });
    if (editing?.id === product.id) resetEditor();
    await loadProducts();
    notify("Item deleted.");
  }));
  actions.append(edit, remove);
  row.append(label, actions);
  return row;
}

find("#cancel-edit").addEventListener("click", resetEditor);
photoFile.addEventListener("change", updatePhotoControls);
itemForm.addEventListener("submit", runAction(itemForm.querySelector("button"), async () => {
  const { photo_file: file, ...json } = Object.fromEntries(new FormData(itemForm));
  json.stock = Number(json.stock);
  if (editing && json.stock === editing.stock) delete json.stock;
  const path = editing ? `/items/${editing.id}` : "/items";
  const method = editing ? "PUT" : "POST";
  const keepUploadedPhoto = !json.photo && editing?.photo.startsWith("/");
  if (file.name || keepUploadedPhoto) {
    if (file.size > 5 * 1024 * 1024) throw new Error("Photo must be 5 MB or smaller.");
    delete json.photo;
    const form = new FormData();
    form.set("details", JSON.stringify(json));
    if (file.name) form.set("photo", file);
    await request(`${path}/with-photo`, { method, form });
  } else {
    if (!json.photo) throw new Error("Choose a photo file or enter a photo URL.");
    await request(path, { method, json });
  }
  resetEditor();
  await Promise.all([loadProducts(), user ? loadCart() : Promise.resolve()]);
  notify("Item saved.");
}));

loadProducts().catch((error) => notify(error.message, true));
if (token) loadAccount().catch((error) => notify(error.message, true));
