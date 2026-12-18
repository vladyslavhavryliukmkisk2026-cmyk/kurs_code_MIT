"use strict";

const $ = id => document.getElementById(id);
const state = {
  view: "discover", pantry: [], favorites: [], recipes: [], shopping: [],
  catalog: [], recommendations: [], visibleCount: 9,
  editingPantry: null, editingShopping: null, editingRecipe: null,
  currentRecipe: null, searchId: 0, detailId: 0, toastTimer: null,
};

function element(tag, className = "", value = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value) node.textContent = value;
  return node;
}

function button(label, className, handler) {
  const node = element("button", className, label);
  node.type = "button";
  node.addEventListener("click", handler);
  return node;
}

function toast(message, error = false) {
  clearTimeout(state.toastTimer);
  const node = $("toast");
  node.textContent = message;
  node.classList.toggle("error", error);
  node.hidden = false;
  state.toastTimer = setTimeout(() => { node.hidden = true; }, 3600);
}

async function request(path, method = "GET", body) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch("web/" + path, options);
  if (response.status === 204) return null;
  let result;
  try { result = await response.json(); }
  catch { throw new Error("Не вдалося отримати відповідь сервера"); }
  if (!response.ok) {
    const detail = result.detail;
    throw new Error(typeof detail === "string" ? detail : "Перевірте введені дані");
  }
  return result;
}

async function action(node, callback) {
  if (node) node.disabled = true;
  try { await callback(); }
  catch (error) { toast(error.message || "Щось пішло не так", true); }
  finally { if (node) node.disabled = false; }
}

function empty(parent, message, loading = false) {
  parent.replaceChildren(element("div", "empty" + (loading ? " loading" : ""), message));
}

function key(recipe) { return recipe.source + ":" + recipe.id; }

function favoriteFor(recipe) {
  return state.favorites.find(item => key(item.recipe) === key(recipe));
}

function imageBox(recipe) {
  const box = element("div", "card-image");
  const fallback = element("div", "image-fallback", "Без фото");
  if (!recipe.image) { box.append(fallback); return box; }
  const img = document.createElement("img");
  img.src = recipe.image;
  img.alt = recipe.title;
  img.loading = "lazy";
  img.addEventListener("error", () => box.replaceChildren(fallback), { once: true });
  box.append(img);
  return box;
}

function card(recipe, match = null) {
  const node = element("article", "card");
  const picture = imageBox(recipe);
  const isFavorite = Boolean(favoriteFor(recipe));
  const heart = button(isFavorite ? "♥" : "♡", "icon-button favorite-icon" + (isFavorite ? " selected" : ""),
    event => action(event.currentTarget, () => toggleFavorite(recipe)));
  heart.setAttribute("aria-label", isFavorite ? "Прибрати з обраного" : "Додати в обране");
  const body = element("div", "card-body");
  body.append(element("h3", "card-title", recipe.title));
  const facts = [recipe.category, recipe.area].filter(Boolean);
  if (facts.length) body.append(element("p", "card-meta", facts.join(" · ")));
  if (match) {
    body.append(element("div", "match", match.match_percent + "% інгредієнтів є"));
    const bar = element("div", "match-bar");
    const fill = element("span");
    fill.style.width = match.match_percent + "%";
    bar.append(fill);
    body.append(bar, element("p", "card-meta", match.missing.length
      ? "Потрібно докупити: " + match.missing.length : "Усі інгредієнти є"));
  }
  const actions = element("div", "card-actions");
  actions.append(button("Переглянути рецепт", "button outline", () => openRecipe(recipe, match)));
  body.append(actions);
  node.append(picture, heart, body);
  return node;
}

function renderCards(parent, recipes, emptyMessage) {
  if (!recipes.length) { empty(parent, emptyMessage); return; }
  parent.replaceChildren(...recipes.map(recipe => card(recipe)));
}

function renderCatalog() {
  renderCards($("catalog-grid"), state.catalog.slice(0, state.visibleCount), "Рецептів не знайдено. Спробуйте інший запит.");
  $("catalog-meta").textContent = state.catalog.length ? "Знайдено: " + state.catalog.length : "";
  $("load-more").hidden = state.catalog.length <= state.visibleCount;
}

function renderRecommendations() {
  const parent = $("recommend-grid");
  if ($("recommend-results").hidden) return;
  if (!state.recommendations.length) { empty(parent, "Відповідних рецептів не знайдено."); return; }
  parent.replaceChildren(...state.recommendations.map(item => card(item.recipe, item)));
}

function renderFavorites() {
  renderCards($("favorites-grid"), state.favorites.map(item => item.recipe), "Зберігайте рецепти, натискаючи сердечко.");
}

function renderOwn() {
  renderCards($("own-grid"), state.recipes, "Ви ще не створили власних рецептів.");
}

function updateBadges() {
  $("pantry-count").textContent = state.pantry.length;
  const count = state.shopping.filter(item => !item.purchased).length;
  $("shopping-count").textContent = count;
  $("shopping-count").hidden = !count;
}

async function refreshFavorites() {
  state.favorites = await request("favorites");
  renderFavorites();
  renderOwn();
  if (state.catalog.length) renderCatalog();
  renderRecommendations();
}

async function toggleFavorite(recipe) {
  const existing = favoriteFor(recipe);
  if (existing) {
    await request("favorites/" + existing.id, "DELETE");
    toast("Рецепт прибрано з обраного");
  } else {
    await request("favorites", "POST", { source: recipe.source, recipe_id: recipe.id });
    toast("Рецепт додано в обране");
  }
  await refreshFavorites();
  if (state.currentRecipe && key(state.currentRecipe) === key(recipe)) {
    const detailButton = $("detail-favorite");
    if (detailButton) detailButton.textContent = favoriteFor(recipe) ? "Прибрати з обраного" : "В обране";
  }
}

function renderPantry() {
  const parent = $("pantry-list");
  if (!state.pantry.length) empty(parent, "Ваш список продуктів порожній.");
  else parent.replaceChildren(...state.pantry.map(item => {
    const row = element("div", "entry");
    const main = element("div", "entry-main");
    main.append(element("div", "entry-name", item.ingredient));
    if (item.quantity !== null || item.unit) {
      main.append(element("div", "entry-meta", [item.quantity, item.unit].filter(value => value !== null && value !== "").join(" ")));
    }
    const actions = element("div", "entry-actions");
    actions.append(
      button("Змінити", "button outline", () => editPantry(item)),
      button("Видалити", "button danger", event => action(event.currentTarget, async () => {
        await request("pantry/" + item.id, "DELETE");
        if (state.editingPantry === item.id) resetPantry();
        await refreshPantry();
        toast("Продукт видалено");
      })),
    );
    row.append(main, actions);
    return row;
  }));
  const select = $("recommend-ingredient");
  const previous = select.value;
  select.replaceChildren(...state.pantry.map(item => {
    const option = element("option", "", item.ingredient);
    option.value = item.ingredient;
    return option;
  }));
  if (state.pantry.some(item => item.ingredient === previous)) select.value = previous;
  $("recommend-form").hidden = !state.pantry.length;
  $("recommend-add").hidden = Boolean(state.pantry.length);
  $("recommend-help").textContent = state.pantry.length
    ? "Виберіть основний продукт. CookMate покаже, яких інгредієнтів бракує."
    : "Додайте продукти, які маєте вдома, щоб знайти відповідні рецепти.";
  updateBadges();
}

async function refreshPantry() {
  state.pantry = await request("pantry");
  state.recommendations = [];
  $("recommend-results").hidden = true;
  renderPantry();
}

function editPantry(item) {
  state.editingPantry = item.id;
  $("pantry-name").value = item.ingredient;
  $("pantry-quantity").value = item.quantity ?? "";
  $("pantry-unit").value = item.unit ?? "";
  $("pantry-submit").textContent = "Зберегти";
  $("pantry-cancel").hidden = false;
  $("pantry-name").focus();
}

function resetPantry() {
  state.editingPantry = null;
  $("pantry-form").reset();
  $("pantry-submit").textContent = "Додати";
  $("pantry-cancel").hidden = true;
}

function itemPayload(name, quantity, unit) {
  return {
    ingredient: $(name).value.trim(),
    quantity: $(quantity).value === "" ? null : Number($(quantity).value),
    unit: $(unit).value.trim() || null,
  };
}

$("pantry-form").addEventListener("submit", event => {
  event.preventDefault();
  action($("pantry-submit"), async () => {
    const payload = itemPayload("pantry-name", "pantry-quantity", "pantry-unit");
    const id = state.editingPantry;
    await request(id ? "pantry/" + id : "pantry", id ? "PATCH" : "POST", payload);
    resetPantry();
    await refreshPantry();
    toast(id ? "Продукт оновлено" : "Продукт додано");
  });
});
$("pantry-cancel").addEventListener("click", resetPantry);

let ingredientTimer;
let ingredientRequest = 0;
function ingredientSuggestions(input) {
  clearTimeout(ingredientTimer);
  const query = input.value.trim();
  const current = ++ingredientRequest;
  if (query.length < 2) return;
  ingredientTimer = setTimeout(async () => {
    try {
      const options = await request("catalog/ingredients?q=" + encodeURIComponent(query) + "&limit=15");
      if (current !== ingredientRequest) return;
      $("ingredient-options").replaceChildren(...options.map(item => {
        const option = document.createElement("option");
        option.value = item.name;
        return option;
      }));
    } catch { return; }
  }, 350);
}
$("pantry-name").addEventListener("input", event => ingredientSuggestions(event.target));
$("shopping-name").addEventListener("input", event => ingredientSuggestions(event.target));

async function searchCatalog(query, mode) {
  const id = ++state.searchId;
  if (!query.trim()) return;
  empty($("catalog-grid"), "Шукаємо рецепти…", true);
  $("catalog-meta").textContent = "";
  $("load-more").hidden = true;
  try {
    const recipes = await request("catalog/recipes?" + mode + "=" + encodeURIComponent(query.trim()));
    if (id !== state.searchId) return;
    state.catalog = recipes;
    state.visibleCount = 9;
    renderCatalog();
  } catch (error) {
    if (id !== state.searchId) return;
    state.catalog = [];
    empty($("catalog-grid"), error.message);
  }
}

$("search-form").addEventListener("submit", event => {
  event.preventDefault();
  document.querySelectorAll(".quick-filters .chip").forEach(node => node.classList.remove("active"));
  searchCatalog($("search-input").value, $("search-mode").value);
});
$("search-mode").addEventListener("change", () => {
  const byIngredient = $("search-mode").value === "ingredient";
  $("search-input").placeholder = byIngredient ? "Інгредієнт англійською…" : "Назва страви англійською…";
  if (byIngredient) $("search-input").setAttribute("list", "ingredient-options");
  else $("search-input").removeAttribute("list");
});
$("search-input").addEventListener("input", event => {
  if ($("search-mode").value === "ingredient") ingredientSuggestions(event.target);
});
document.querySelectorAll("[data-search]").forEach(node => node.addEventListener("click", () => {
  document.querySelectorAll("[data-search]").forEach(chip => chip.classList.toggle("active", chip === node));
  $("search-mode").value = "name";
  $("search-mode").dispatchEvent(new Event("change"));
  $("search-input").value = node.dataset.search;
  searchCatalog(node.dataset.search, "name");
}));
$("load-more").addEventListener("click", () => { state.visibleCount += 9; renderCatalog(); });

$("recommend-form").addEventListener("submit", event => {
  event.preventDefault();
  $("recommend-results").hidden = false;
  empty($("recommend-grid"), "Порівнюємо інгредієнти…", true);
  action(event.submitter, async () => {
    try {
      state.recommendations = await request("recommendations?ingredient=" + encodeURIComponent($("recommend-ingredient").value));
      renderRecommendations();
    } catch (error) {
      state.recommendations = [];
      empty($("recommend-grid"), error.message);
      throw error;
    }
  });
});

async function refreshOwn() {
  state.recipes = await request("recipes");
  renderOwn();
}

async function findRecipe(recipe) {
  return request((recipe.source === "own" ? "recipes/" : "catalog/recipes/") + recipe.id);
}

async function openRecipe(recipe, match = null) {
  const id = ++state.detailId;
  const dialog = $("recipe-dialog");
  $("detail-source").textContent = recipe.source === "own" ? "Власний рецепт" : "TheMealDB";
  empty($("detail-content"), "Завантажуємо рецепт…", true);
  if (!dialog.open) dialog.showModal();
  try {
    const detail = await findRecipe(recipe);
    if (!dialog.open || id !== state.detailId) return;
    state.currentRecipe = detail;
    renderDetail(detail, match);
  } catch (error) {
    if (id === state.detailId) empty($("detail-content"), error.message);
  }
}

function renderDetail(recipe, match) {
  const parent = $("detail-content");
  const head = element("div", "detail-head");
  const description = element("div");
  const title = element("h2", "detail-title", recipe.title);
  title.id = "detail-title";
  description.append(title);
  const facts = [recipe.category, recipe.area].filter(Boolean);
  if (facts.length) description.append(element("p", "", facts.join(" · ")));
  if (match) description.append(element("p", "match", match.match_percent + "% інгредієнтів є; відсутні: " + match.missing.length));
  head.append(imageBox(recipe), description);

  const ingredients = element("div", "detail-ingredients");
  for (const ingredient of recipe.ingredients) {
    const row = element("div", "ingredient-line");
    row.append(element("span", "", ingredient.name), element("span", "", ingredient.measure || "—"));
    ingredients.append(row);
  }
  const instructions = element("p", "instructions", recipe.instructions || "Інструкції відсутні");
  const actions = element("div", "dialog-actions");
  const favorite = button(favoriteFor(recipe) ? "Прибрати з обраного" : "В обране", "button outline",
    event => action(event.currentTarget, () => toggleFavorite(recipe)));
  favorite.id = "detail-favorite";
  actions.append(favorite, button("Докупити інгредієнти", "button primary", event => action(event.currentTarget, async () => {
    const result = await request("shopping-list/from-recipe", "POST", { source: recipe.source, recipe_id: recipe.id });
    await refreshShopping();
    toast(result.added.length ? "Додано продуктів: " + result.added.length : "Усі потрібні продукти вже є або додані");
  })));
  if (recipe.source === "own") {
    actions.append(
      button("Редагувати", "button outline", () => { $("recipe-dialog").close(); openEditor(recipe); }),
      button("Видалити", "button danger", event => action(event.currentTarget, async () => {
        if (!window.confirm("Видалити цей рецепт?")) return;
        await request("recipes/" + recipe.id, "DELETE");
        $("recipe-dialog").close();
        await refreshOwn();
        await refreshFavorites();
        toast("Рецепт видалено");
      })),
    );
  }
  parent.replaceChildren(head, element("h3", "", "Інгредієнти"), ingredients, element("h3", "", "Приготування"), instructions, actions);
  if (recipe.source === "external" && recipe.source_url) {
    const link = element("a", "hint", "Джерело рецепта ↗");
    link.href = recipe.source_url; link.target = "_blank"; link.rel = "noopener noreferrer";
    parent.append(link);
  }
}
$("recipe-dialog").addEventListener("close", () => { state.currentRecipe = null; state.detailId++; });

function ingredientRow(item = {name: "", measure: ""}) {
  const row = element("div", "ingredient-row");
  const name = document.createElement("input");
  name.placeholder = "Інгредієнт"; name.required = true; name.maxLength = 100; name.value = item.name || "";
  name.setAttribute("list", "ingredient-options"); name.setAttribute("aria-label", "Назва інгредієнта");
  name.addEventListener("input", event => ingredientSuggestions(event.target));
  const measure = document.createElement("input");
  measure.placeholder = "Кількість"; measure.maxLength = 120; measure.value = item.measure || "";
  measure.setAttribute("aria-label", "Кількість інгредієнта");
  const remove = button("×", "icon-button", () => {
    if ($("ingredient-rows").children.length > 1) row.remove();
    else { name.value = ""; measure.value = ""; }
  });
  remove.setAttribute("aria-label", "Видалити інгредієнт");
  row.append(name, measure, remove);
  return row;
}

function openEditor(recipe = null) {
  state.editingRecipe = recipe ? recipe.id : null;
  $("recipe-form").reset();
  $("editor-title").textContent = recipe ? "Редагувати рецепт" : "Новий рецепт";
  for (const [field, value] of Object.entries({
    title: recipe?.title, category: recipe?.category, area: recipe?.area,
    image: recipe?.image, instructions: recipe?.instructions,
  })) $("recipe-" + field).value = value || "";
  $("ingredient-rows").replaceChildren(...(recipe?.ingredients || [{name: "", measure: ""}]).map(ingredientRow));
  $("editor-dialog").showModal();
}

$("new-recipe").addEventListener("click", () => openEditor());
$("add-ingredient-row").addEventListener("click", () => {
  if ($("ingredient-rows").children.length < 50) $("ingredient-rows").append(ingredientRow());
});
$("recipe-form").addEventListener("submit", event => {
  event.preventDefault();
  action(event.submitter, async () => {
    const payload = {
      title: $("recipe-title").value.trim(),
      instructions: $("recipe-instructions").value.trim(),
      category: $("recipe-category").value.trim() || null,
      area: $("recipe-area").value.trim() || null,
      image: $("recipe-image").value.trim() || null,
      ingredients: [...$("ingredient-rows").children].map(row => ({
        name: row.children[0].value.trim(), measure: row.children[1].value.trim(),
      })),
    };
    const id = state.editingRecipe;
    await request(id ? "recipes/" + id : "recipes", id ? "PATCH" : "POST", payload);
    $("editor-dialog").close();
    await refreshOwn();
    await refreshFavorites();
    toast("Рецепт збережено");
  });
});

function renderShopping() {
  const parent = $("shopping-list");
  if (!state.shopping.length) empty(parent, "Список покупок порожній.");
  else parent.replaceChildren(...state.shopping.map(item => {
    const row = element("div", "entry" + (item.purchased ? " purchased" : ""));
    const check = document.createElement("input");
    check.type = "checkbox"; check.checked = item.purchased; check.className = "check";
    check.setAttribute("aria-label", "Придбано " + item.ingredient);
    check.addEventListener("change", () => action(check, async () => {
      try {
        await request("shopping-list/" + item.id, "PATCH", { purchased: check.checked });
        await refreshShopping();
      } catch (error) { check.checked = item.purchased; throw error; }
    }));
    const main = element("div", "entry-main");
    main.append(element("div", "entry-name", item.ingredient));
    const meta = item.measure || [item.quantity, item.unit].filter(value => value !== null && value !== "").join(" ");
    if (meta) main.append(element("div", "entry-meta", meta));
    const actions = element("div", "entry-actions");
    actions.append(
      button("Змінити", "button outline", () => editShopping(item)),
      button("Видалити", "button danger", event => action(event.currentTarget, async () => {
        await request("shopping-list/" + item.id, "DELETE");
        if (state.editingShopping === item.id) resetShopping();
        await refreshShopping();
      })),
    );
    row.append(check, main, actions);
    return row;
  }));
  updateBadges();
}

async function refreshShopping() {
  state.shopping = await request("shopping-list");
  renderShopping();
}

function editShopping(item) {
  state.editingShopping = item.id;
  $("shopping-name").value = item.ingredient;
  $("shopping-quantity").value = item.quantity ?? "";
  $("shopping-unit").value = item.unit ?? "";
  $("shopping-submit").textContent = "Зберегти";
  $("shopping-cancel").hidden = false;
  $("shopping-name").focus();
}

function resetShopping() {
  state.editingShopping = null;
  $("shopping-form").reset();
  $("shopping-submit").textContent = "Додати";
  $("shopping-cancel").hidden = true;
}

$("shopping-form").addEventListener("submit", event => {
  event.preventDefault();
  action($("shopping-submit"), async () => {
    const payload = itemPayload("shopping-name", "shopping-quantity", "shopping-unit");
    if (state.editingShopping && (payload.quantity !== null || payload.unit !== null)) payload.measure = null;
    const id = state.editingShopping;
    await request(id ? "shopping-list/" + id : "shopping-list", id ? "PATCH" : "POST", payload);
    resetShopping();
    await refreshShopping();
    toast("Список покупок оновлено");
  });
});
$("shopping-cancel").addEventListener("click", resetShopping);

document.querySelectorAll("[data-close]").forEach(node => node.addEventListener("click", () => $(node.dataset.close).close()));

function selectView(view) {
  state.view = view;
  document.querySelectorAll(".view").forEach(node => { node.hidden = node.id !== "view-" + view; });
  document.querySelectorAll("[data-view]").forEach(node => {
    node.classList.toggle("active", node.dataset.view === view);
    if (node.dataset.view === view) node.setAttribute("aria-current", "page");
    else node.removeAttribute("aria-current");
  });
  window.scrollTo({ top: 0, behavior: "instant" });
  if (view === "pantry") action(null, refreshPantry);
  if (view === "recipes") action(null, refreshOwn);
  if (view === "favorites") action(null, refreshFavorites);
  if (view === "shopping") action(null, refreshShopping);
}
document.querySelectorAll("[data-view]").forEach(node => node.addEventListener("click", () => selectView(node.dataset.view)));
document.querySelectorAll("[data-go]").forEach(node => node.addEventListener("click", () => selectView(node.dataset.go)));

async function initialize() {
  await Promise.allSettled([
    action(null, refreshPantry), action(null, refreshFavorites), action(null, refreshShopping),
  ]);
  await searchCatalog("Chicken", "name");
}
initialize();
