async Task Handle(Order order) {
    await db.BeginAsync();
    db.TrackOrder(order);
    db.TrackEvent(other.Id);
    await db.FlushAsync();
    await db.CommitAsync();
}
async Task Relay(Event e) {
    await broker.PublishConfirmedAsync(e);
    await db.MarkSentAsync(e);
}
