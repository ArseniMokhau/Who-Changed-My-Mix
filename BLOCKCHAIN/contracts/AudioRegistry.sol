// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import {EIP712} from "@openzeppelin/contracts/utils/cryptography/EIP712.sol";

/// @title AudioRegistry
/// @notice On-chain registry of audio fingerprints (SHA-256 of the file).
/// Songs: a hash, registered by the backend. Versions: a hash with its parent versions and the
/// hash of its metadata, signed by the author. Details live off-chain; the chain only proves
/// what was registered, when, and by whom.
contract AudioRegistry is EIP712 {
    struct Record {
        uint64 registeredAt; // block timestamp, 0 = not registered
        address registrant;
    }

    /// @dev The author signs exactly these fields (EIP-712), so nobody can change one of them later.
    struct Version {
        bytes32 fileHash;
        bytes32[] parents; // file hashes of the versions this one was made from
        bytes32 metadataHash; // SHA-256 of the metadata JSON, which is stored off-chain
        address author;
    }

    struct VersionRecord {
        uint64 registeredAt; // block timestamp, 0 = not registered
        address author;
        bytes32 metadataHash;
        bytes32[] parents;
    }

    enum Rejection {
        ZeroFileHash,
        UnknownParent,
        WrongSignature
    }

    bytes32 private constant VERSION_TYPEHASH =
        keccak256("Version(bytes32 fileHash,bytes32[] parents,bytes32 metadataHash,address author)");

    /// @notice The only account allowed to register hashes (the backend's wallet).
    address public immutable registrar;

    mapping(bytes32 fileHash => Record) private records;
    mapping(bytes32 fileHash => VersionRecord) private versions;

    event SongRegistered(bytes32 indexed fileHash, address indexed registrant, uint64 registeredAt);
    event VersionRegistered(
        bytes32 indexed fileHash,
        address indexed author,
        bytes32 metadataHash,
        bytes32[] parents,
        uint64 registeredAt
    );
    event VersionRejected(bytes32 indexed fileHash, Rejection reason);

    error NotRegistrar(address caller);
    error EmptyBatch();
    error ZeroHash();
    error LengthMismatch(uint256 versionCount, uint256 signatureCount);

    constructor(address registrar_) EIP712("AudioRegistry", "1") {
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

    /// @notice Registers signed versions in one transaction. The backend pays, the authors sign.
    /// Parents must be registered already or come earlier in the same batch.
    /// Registered versions are skipped, so a batch can be resubmitted. A version that breaks a
    /// rule is left out with a VersionRejected event, so it cannot hold up the others.
    /// @return added The number of versions that were newly registered.
    function registerVersions(
        Version[] calldata newVersions,
        bytes[] calldata signatures
    ) external returns (uint256 added) {
        if (msg.sender != registrar) revert NotRegistrar(msg.sender);
        if (newVersions.length == 0) revert EmptyBatch();
        if (newVersions.length != signatures.length) revert LengthMismatch(newVersions.length, signatures.length);

        uint64 timestamp = uint64(block.timestamp);
        for (uint256 i = 0; i < newVersions.length; i++) {
            Version calldata version = newVersions[i];
            if (versions[version.fileHash].registeredAt != 0) continue;

            (bool accepted, Rejection reason) = checkVersion(version, signatures[i]);
            if (!accepted) {
                emit VersionRejected(version.fileHash, reason);
                continue;
            }
            versions[version.fileHash] = VersionRecord({
                registeredAt: timestamp,
                author: version.author,
                metadataHash: version.metadataHash,
                parents: version.parents
            });
            emit VersionRegistered(
                version.fileHash,
                version.author,
                version.metadataHash,
                version.parents,
                timestamp
            );
            added++;
        }
    }

    /// @return The record of a version; registeredAt is 0 if it is not registered.
    function getVersion(bytes32 fileHash) external view returns (VersionRecord memory) {
        return versions[fileHash];
    }

    function checkVersion(
        Version calldata version,
        bytes calldata signature
    ) private view returns (bool accepted, Rejection reason) {
        if (version.fileHash == bytes32(0)) return (false, Rejection.ZeroFileHash);
        for (uint256 i = 0; i < version.parents.length; i++) {
            if (versions[version.parents[i]].registeredAt == 0) return (false, Rejection.UnknownParent);
        }

        bytes32 digest = _hashTypedDataV4(
            keccak256(
                abi.encode(
                    VERSION_TYPEHASH,
                    version.fileHash,
                    keccak256(abi.encodePacked(version.parents)),
                    version.metadataHash,
                    version.author
                )
            )
        );
        (address signer, ECDSA.RecoverError error, ) = ECDSA.tryRecover(digest, signature);
        if (error != ECDSA.RecoverError.NoError || signer != version.author) {
            return (false, Rejection.WrongSignature);
        }
        return (true, reason);
    }
}
