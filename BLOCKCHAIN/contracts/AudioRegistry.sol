// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// @title AudioRegistry
/// @notice On-chain registry of original song fingerprints (SHA-256 of the audio file).
/// Song details (title, artist) live off-chain in the backend database; the chain only
/// proves that a hash was registered, when, and by whom.
contract AudioRegistry {
    struct Record {
        uint64 registeredAt; // block timestamp, 0 = not registered
        address registrant;
    }

    /// @notice The only account allowed to register hashes (the backend's wallet).
    address public immutable registrar;

    mapping(bytes32 fileHash => Record) private records;

    event SongRegistered(bytes32 indexed fileHash, address indexed registrant, uint64 registeredAt);

    error NotRegistrar(address caller);
    error EmptyBatch();
    error ZeroHash();

    constructor(address registrar_) {
        registrar = registrar_;
    }

    /// @notice Registers many hashes in one transaction.
    /// Hashes that are already registered are skipped, so a batch can be safely
    /// resubmitted after a timeout without reverting.
    /// @return added The number of hashes that were newly registered.
    function registerBatch(bytes32[] calldata fileHashes) external returns (uint256 added) {
        if (msg.sender != registrar) revert NotRegistrar(msg.sender);
        if (fileHashes.length == 0) revert EmptyBatch();

        uint64 timestamp = uint64(block.timestamp);
        for (uint256 i = 0; i < fileHashes.length; i++) {
            bytes32 fileHash = fileHashes[i];
            if (fileHash == bytes32(0)) revert ZeroHash();
            if (records[fileHash].registeredAt != 0) continue;

            records[fileHash] = Record({registeredAt: timestamp, registrant: msg.sender});
            emit SongRegistered(fileHash, msg.sender, timestamp);
            added++;
        }
    }

    function isRegistered(bytes32 fileHash) external view returns (bool) {
        return records[fileHash].registeredAt != 0;
    }

    /// @return registeredAt Block timestamp of registration, 0 if not registered.
    /// @return registrant Account that registered the hash, zero address if not registered.
    function getRecord(bytes32 fileHash) external view returns (uint64 registeredAt, address registrant) {
        Record memory record = records[fileHash];
        return (record.registeredAt, record.registrant);
    }
}
