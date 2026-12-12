/** Spanish messages for the booking error codes returned by the API. */
export function bookingErrorMessage(code: string): string {
  switch (code) {
    case "LOCK_EXPIRED":
      return "Tu bloqueo de asiento expiró. Vuelve al mapa y elige de nuevo.";
    case "SEAT_BOOKED":
      return "Alguien tomó ese asiento justo antes. Vuelve al mapa de asientos.";
    case "PAYMENT_DECLINED":
      return "El pago fue rechazado. Verifica los datos de tu tarjeta.";
    case "FLIGHT_NOT_BOOKABLE":
      return "Este vuelo ya no admite reservas.";
    case "FLIGHT_DEPARTED":
      return "Este vuelo ya salió. No es posible reservar.";
    default:
      return "No se pudo completar la compra. Intenta de nuevo.";
  }
}
