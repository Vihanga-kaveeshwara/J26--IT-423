/** Starts the real Express app (no database) for end-to-end testing. ML_SERVICE_URL and PORT come from the environment. */
import { createApp } from '../app';
const port = Number(process.env.PORT ?? 5765);
createApp().listen(port, '127.0.0.1', () => console.log(`e2e express listening on ${port}`));
