const test = require('node:test');
const assert = require('node:assert/strict');
const { register, versions } = require('../src/neurotrace/blockchain/audit/ledger');

function context() {
    const state = new Map();
    return {
        clientIdentity: {
            getID: () => 'x509::/CN=User1@org1.example.com::/CN=ca',
            getMSPID: () => 'Org1MSP'
        },
        stub: {
            getState: key => state.get(key) || Buffer.alloc(0),
            putState: (key, value) => state.set(key, value),
            createCompositeKey: (key, args) => JSON.stringify([key, ...args]),
            getChannelID: () => 'neurotracechannel',
            getTxID: () => 'tx' + state.size,
            getTxTimestamp: () => ({seconds: 1700000000, nanos: 123000000}),
            invokeChaincode(name, [fn, payload], channel) {
                assert.equal(name, 'neurotrace');
                assert.equal(fn, 'NeuroTraceContract:RegisterArtifact');
                assert.equal(channel, 'neurotracechannel');
                assert.equal(JSON.parse(payload).audit, undefined);
                return {status: 200};
            }
        }
    };
}

const first = {caseId: 'CASE_1', artifactType: 'prediction', artifactId: 'a',
    sha256: 'a'.repeat(64), timestamp: '2026-01-01T00:00:00Z',
    audit: {actor: 'user:alice', action: 'create'}};
const next = {...first, artifactId: 'b', sha256: 'b'.repeat(64),
    audit: {actor: 'user:bob', action: 'new_version', previous_id: 'a', previous_sha256: first.sha256}};

test('historique, refus des doublons, des empreintes incohérentes et des branches', async () => {
    const ctx = context();
    await register(ctx, first);
    await assert.rejects(register(ctx, first), /déjà/);
    await assert.rejects(register(ctx, {...next, audit: {...next.audit, previous_sha256: next.sha256}}), /incohérent/);
    await register(ctx, next);
    await assert.rejects(register(ctx, {...next, artifactId: 'c'}), /obsolète/);
    const history = await versions(ctx.stub, 'b');
    assert.deepEqual(history.map(e => e.audit.actor), ['user:bob', 'user:alice']);
    assert.equal(history[0].proposedAt, '2023-11-14T22:13:20.123Z');
    assert.equal(history[0].audit.previous_sha256, history[1].sha256);
    assert.notEqual(history[0].txId, history[1].txId);
});

test('échec du contrat principal ou identité non autorisée', async () => {
    const ctx = context();
    ctx.stub.invokeChaincode = () => ({status: 500, message: 'refus'});
    await assert.rejects(register(ctx, first), /refus/);
    ctx.clientIdentity.getMSPID = () => 'Org2MSP';
    await assert.rejects(register(ctx, first), /Signataire/);
    assert.deepEqual(await versions(ctx.stub, 'a'), []);
});
