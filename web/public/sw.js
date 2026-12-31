self.addEventListener("push", (e) =>
  e.waitUntil(
    self.registration.showNotification("UCMS", { body: e.data.json().message }),
  ),
);
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(clients.openWindow("/"));
});
