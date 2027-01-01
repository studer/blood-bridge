import Foundation
import Security

let query: [String: Any] = [
    kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "local.blood-bridge.synthetic-mail",
    kSecAttrAccount as String: "demo-read-session",
    kSecAttrSynchronizable as String: false
]

switch CommandLine.arguments.last {
case "load":
    var item: CFTypeRef?
    let request = query.merging([kSecReturnData as String: true]) { _, new in new }
    let status = SecItemCopyMatching(request as CFDictionary, &item)
    if status == errSecItemNotFound { exit(0) }
    guard status == errSecSuccess, let data = item as? Data else { exit(1) }
    FileHandle.standardOutput.write(data)
case "save":
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard !data.isEmpty && data.count < 256 else { exit(1) }
    let value = [kSecValueData as String: data]
    let record = query.merging(value) { _, new in new }
    let status = SecItemAdd(record as CFDictionary, nil)
    if status == errSecDuplicateItem {
        guard SecItemUpdate(query as CFDictionary, value as CFDictionary) == errSecSuccess else { exit(1) }
    } else if status != errSecSuccess { exit(1) }
case "delete":
    let status = SecItemDelete(query as CFDictionary)
    guard status == errSecSuccess || status == errSecItemNotFound else { exit(1) }
default:
    exit(2)
}
