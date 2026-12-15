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
 telemetry.Record();
telemetry.Record();
telemetry.Record();
telemetry.Record();
telemetry.Record();
telemetry.Record();
telemetry.Record();
telemetry.Record();
telemetry.Record();
telemetry.Record();
await Publish();
 await db.MarkSent(e.Id);
}

async Task Publish() { await broker.PublishConfirmed(e.Id); }
