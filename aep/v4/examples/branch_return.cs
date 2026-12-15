async Task Handle(Order order) {
 await db.Begin();
 db.TrackOrder();
 await db.Flush();
 var id = order.Id;
 db.TrackEvent(id);
 await db.Flush();
 await db.Commit();
}
async Task Relay(Event e) {
 if (flag) { await broker.PublishConfirmed(e.Id); } else { return; }
 await db.MarkSent(e.Id);
}
