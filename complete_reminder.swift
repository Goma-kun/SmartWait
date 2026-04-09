#!/usr/bin/swift
import EventKit
import Foundation

guard CommandLine.arguments.count > 1 else {
    fputs("Usage: complete_reminder.swift <calendarItemIdentifier>\n", stderr)
    exit(1)
}

let targetId = CommandLine.arguments[1]
let store = EKEventStore()
let sema = DispatchSemaphore(value: 0)
var success = false

store.requestFullAccessToReminders { granted, error in
    guard granted, error == nil else {
        sema.signal()
        return
    }
    let pred = store.predicateForIncompleteReminders(
        withDueDateStarting: nil, ending: nil, calendars: nil)
    store.fetchReminders(matching: pred) { reminders in
        if let r = reminders?.first(where: { $0.calendarItemIdentifier == targetId }) {
            r.isCompleted = true
            do {
                try store.save(r, commit: true)
                success = true
            } catch {
                fputs("save error: \(error)\n", stderr)
            }
        } else {
            fputs("reminder not found: \(targetId)\n", stderr)
        }
        sema.signal()
    }
}

sema.wait()
print(success ? "OK" : "FAIL")
