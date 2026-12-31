'use strict';

async function read(stub, id) {
    const bytes = await stub.getState('audit:' + id);
    return bytes.length ? JSON.parse(bytes.toString()) : null;
}

async function register({stub, clientIdentity}, input) {
    const {audit, ...artifact} = input;
    const {artifactId, caseId, artifactType, sha256, timestamp} = artifact;
    const signer = clientIdentity.getID();
    if (clientIdentity.getMSPID() !== 'Org1MSP' ||
        !/\/CN=User1@org1\.example\.com(?:\/|::)/.test(signer)) {
        throw Error('Signataire de la passerelle requis');
    }
    if (!artifactId || !caseId || !artifactType || !/^[a-f0-9]{64}$/.test(sha256) ||
        !Number.isFinite(Date.parse(timestamp)) || !audit ||
        typeof audit.actor !== 'string' || !/^(user:.+|service:local|demo:anonymous)$/.test(audit.actor)) {
        throw Error('Métadonnées invalides');
    }
    if (await read(stub, artifactId)) throw Error('Version déjà enregistrée');
    const head = stub.createCompositeKey('latest', [caseId, artifactType]);
    const latest = (await stub.getState(head)).toString();
    if (latest && latest !== audit.previous_id) throw Error('Version obsolète');
    if (audit.previous_id) {
        const previous = await read(stub, audit.previous_id);
        if (audit.action !== 'new_version' || audit.previous_id === artifactId ||
            !/^[a-f0-9]{64}$/.test(audit.previous_sha256) ||
            (previous && (previous.caseId !== caseId || previous.artifactType !== artifactType ||
                previous.sha256 !== audit.previous_sha256))) throw Error('Prédécesseur incohérent');
    } else if (audit.action !== 'create' || audit.previous_sha256 != null) {
        throw Error('Création incohérente');
    }
    // Même canal, donc une seule transaction pour les deux contrats.
    const result = await stub.invokeChaincode('neurotrace', [
        'NeuroTraceContract:RegisterArtifact', JSON.stringify(artifact)
    ], stub.getChannelID());
    if (result.status !== 200) throw Error(result.message || 'Échec RegisterArtifact');
    const time = stub.getTxTimestamp();
    const event = {
        artifactId, caseId, artifactType, sha256, timestamp, audit,
        parentArtifactId: artifact.parentArtifactId || null, modelVersion: artifact.modelVersion,
        txId: stub.getTxID(), signer, msp: clientIdentity.getMSPID(),
        proposedAt: new Date(Number(time.seconds.toString()) * 1000 +
            Math.floor(time.nanos / 1000000)).toISOString()
    };
    await stub.putState('audit:' + artifactId, Buffer.from(JSON.stringify(event)));
    await stub.putState(head, Buffer.from(artifactId));
    return event;
}

async function versions(stub, id) {
    const events = [];
    const seen = new Set();
    while (id) {
        if (seen.has(id)) throw Error('Cycle dans les versions');
        seen.add(id);
        const event = await read(stub, id);
        if (!event) break;
        events.push(event);
        id = event.audit.previous_id;
    }
    return events;
}

module.exports = {register, versions};
