Cypress.on("window:before:load", (win) => {
  if (!win.localStorage.getItem("tms_token")) {
    const payload = win.btoa(JSON.stringify({ exp: 4102444800 }));
    win.localStorage.setItem("tms_token", `e30.${payload}.test-signature`);
  }

  if (!win.localStorage.getItem("tms_user_role")) {
    win.localStorage.setItem("tms_user_role", "SUPER_ADMIN");
  }
  if (!win.localStorage.getItem("tms_username")) {
    win.localStorage.setItem("tms_username", "cypress-test");
  }
  if (!win.localStorage.getItem("tms_user_nom")) {
    win.localStorage.setItem("tms_user_nom", "Utilisateur Cypress");
  }
});
