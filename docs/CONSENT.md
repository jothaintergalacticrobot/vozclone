# Creating voices with consent

> Non-profit project, made only to learn about the subject. Still under development, but in principle a functional beta. · [Español más abajo](#crear-voces-con-consentimiento)

**Rule of this tool: a voice that is not yours, or not under a free licence, cannot be used without the holder’s consent.** A voice is a personal biometric trait; cloning it without permission can harm people and may be illegal where you live. A dataset licence (for example CC BY) is a different thing from the speaker’s permission to be cloned.

## What the tool does and does not do

- It **records** the permission: a signed document (with its SHA-256 hash), the holder’s name, the scope of use, an expiry date, and a fresh recording of the holder reading a **single-use phrase** with a random three-word code. Whisper checks that the phrase was read (similarity ≥ 0.7 and the final code present).
- It **does not** verify identity or signature, and it does **not** compare speakers automatically. You review the permission manually and confirm it.
- A voice can be **revoked** at any time: use stops, derived audio is erased, and a tombstone with the document hash stays in the audit trail. Audio exported earlier is not recalled.

## Step by step

1. **Get the permission in writing** from the voice holder. The [template](#permission-template) below is a starting point; adapt it and have a lawyer review it if the use is not purely personal. State the scope (for example “personal tests and learning demos”) and an expiry date.
2. **Record samples** of that one person: 20–30 s in total, quiet room, no music, no other voices. Upload them in *Prepare voice* (or record with the microphone). Review level, clipping and noise warnings; optionally transcribe.
3. **Create the voice (draft).** Name it, say where the samples come from and tick that you are the holder or have their authorisation. The voice stays a *draft*: it cannot generate anything yet.
4. In **My voices** press *Register consent* on the draft:
   1. type the holder’s name, the scope and the expiry date;
   2. attach the signed document (PDF or image);
   3. press *Generate phrase*; the holder reads it aloud and you record it (the phrase expires after ten minutes and works once);
   4. tick that you have reviewed the permission and that it covers these samples and scope;
   5. press *Check and register*.
5. The voice becomes **registered** and appears in the studio. When the expiry date passes it becomes **expired** and must be registered again; *Revoke* ends it earlier.

## Never

- Use a voice of a person who has not agreed, a public figure or a deceased person without lawful permission.
- Present generated audio as a real recording, or use it to deceive, defraud or impersonate.
- Commit voices, samples, consent documents or `voices/` to a public repository.

## Permission template

> I, **[full name]**, authorise **[name of the person or project]** to record samples of my voice and to create a synthetic copy of it, only for **[scope: e.g. personal tests and learning demos]**, until **[date]**. I understand that I can withdraw this permission at any time by notifying **[contact]**, after which the copy will be deleted and no longer used. The generated audio will be described as synthetic.
>
> Date: ______ · Signature: ______

---

# Crear voces con consentimiento

> Proyecto sin ánimo de lucro, hecho solo para aprender sobre el tema. Aún en desarrollo, pero en principio es una beta funcional.

**Regla de esta herramienta: una voz que no es tuya, o que no tiene licencia libre, no se puede usar sin el consentimiento de su titular.** La voz es un rasgo personal biométrico; clonarla sin permiso puede dañar a personas y puede ser ilegal donde vives. La licencia de un dataset (por ejemplo CC BY) no es el permiso del hablante para ser clonado.

## Qué hace y qué no hace la herramienta

- **Registra** el permiso: un documento firmado (con su hash SHA-256), el nombre del titular, el alcance del uso, una fecha de caducidad y una grabación nueva del titular leyendo una **frase de un solo uso** con un código aleatorio de tres palabras. Whisper comprueba que se leyó la frase (parecido ≥ 0,7 y código final presente).
- **No** verifica la identidad ni la firma, y **no** compara hablantes automáticamente. Tú revisas el permiso a mano y lo confirmas.
- Una voz se puede **revocar** en cualquier momento: se deja de poder usar, se borra el audio derivado y queda una lápida con el hash del documento en el registro de auditoría. El audio exportado antes no se puede recuperar.

## Paso a paso

1. **Consigue el permiso por escrito** del titular de la voz. La [plantilla](#plantilla-de-permiso) de abajo es un punto de partida; adáptala y que la revise un profesional si el uso no es puramente personal. Indica el alcance (por ejemplo «pruebas personales y demos de aprendizaje») y una fecha de caducidad.
2. **Graba muestras** de esa única persona: 20–30 s en total, sala silenciosa, sin música ni otras voces. Súbelas en *Preparar voz* (o graba con el micrófono). Revisa los avisos de nivel, saturación y ruido; la transcripción es opcional.
3. **Crea la voz (borrador).** Ponle nombre, indica el origen de las muestras y marca que eres el titular o tienes su autorización. La voz queda como *borrador*: todavía no puede generar nada.
4. En **Mis voces** pulsa *Registrar consentimiento* en el borrador:
   1. escribe el nombre del titular, el alcance y la fecha de caducidad;
   2. adjunta el documento firmado (PDF o imagen);
   3. pulsa *Generar frase*; el titular la lee en voz alta y tú la grabas (la frase caduca a los diez minutos y sirve una sola vez);
   4. marca que has revisado el permiso y que cubre estas muestras y este alcance;
   5. pulsa *Comprobar y registrar*.
5. La voz pasa a **registrada** y aparece en el estudio. Al llegar la fecha de caducidad pasa a **caducada** y hay que registrarla de nuevo; *Revocar* la termina antes.

## Nunca

- Uses la voz de una persona que no ha aceptado, de un personaje público o de una persona fallecida sin permiso legítimo.
- Presentes el audio generado como una grabación real, ni lo uses para engañar, estafar o suplantar.
- Subas voces, muestras, documentos de consentimiento ni la carpeta `voices/` a un repositorio público.

## Plantilla de permiso

> Yo, **[nombre completo]**, autorizo a **[nombre de la persona o del proyecto]** a grabar muestras de mi voz y a crear una copia sintética de ella, solo para **[alcance: p. ej. pruebas personales y demos de aprendizaje]**, hasta el **[fecha]**. Entiendo que puedo retirar este permiso en cualquier momento avisando a **[contacto]**, tras lo cual la copia se borrará y dejará de usarse. El audio generado se presentará como sintético.
>
> Fecha: ______ · Firma: ______
