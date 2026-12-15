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
 try { await broker.PublishConfirmed(e.Id); } catch { throw; }
 await db.MarkSent(e.Id);
}
