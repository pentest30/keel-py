async Task Handle(Order order) {
 await db.Begin();
 db.TrackOrder();
 var id = order.Id;
 await db.Flush();
 db.TrackEvent(id);
 await db.Flush();
 await db.Commit();
}
async Task Relay(Event e) {
 await broker.PublishConfirmed(e.Id);
 await db.MarkSent(e.Id);
}
