# Notas técnicas

- Se observó incremento de latencia P95 en API de pedidos.
- Causa principal: saturación del pool de conexiones a base de datos.
- Se detectó lock contention en transacciones concurrentes.
- Riesgo: degradación de experiencia de usuario y caída de conversión.
- Acción propuesta: ajustar pool, optimizar consultas y aplicar caché de lectura.
