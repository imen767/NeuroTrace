'use strict';
const { Contract } = require('fabric-contract-api');
const ledger = require('./ledger');

class AuditContract extends Contract {
    constructor() { super('AuditContract'); }

    async RegisterArtifact(ctx, raw) {
        return JSON.stringify(await ledger.register(ctx, JSON.parse(raw)));
    }

    async Versions(ctx, id) {
        return JSON.stringify(await ledger.versions(ctx.stub, id));
    }
}

module.exports.contracts = [AuditContract];
