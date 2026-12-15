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
 await broker.PublishConfirmed(e.Id);
 await db.MarkSent(other.Id);
}
