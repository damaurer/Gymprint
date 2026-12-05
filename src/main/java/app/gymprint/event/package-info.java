/**
 * Domänenereignisse über eine transaktionale Outbox (#64, ADR 0038). Ein Fachmodul meldet ein Ereignis mit
 * {@link app.gymprint.event.DomainEvents#publish} in der Transaktion seiner Änderung; nach dem Commit stellt
 * {@link app.gymprint.event.OutboxDispatcher} es an die Spring-Listener zu, genau einmal und mit Wiederholung.
 *
 * <p>Ereignisse tragen nur IDs und die nötigsten Werte. Andere Module hören auf sie statt fremde Repositories zu lesen.
 */
package app.gymprint.event;
