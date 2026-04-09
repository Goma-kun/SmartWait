#!/usr/bin/swift
import EventKit
import Foundation

let store = EKEventStore()
let sema = DispatchSemaphore(value: 0)

store.requestFullAccessToReminders { granted, error in
    defer { sema.signal() }
    guard granted, error == nil else {
        fputs("Permission denied or error: \(error?.localizedDescription ?? "unknown")\n", stderr)
        return
    }

    let predicate = store.predicateForIncompleteReminders(
        withDueDateStarting: nil,
        ending: nil,
        calendars: nil
    )

    store.fetchReminders(matching: predicate) { reminders in
        defer { sema.signal() }
        guard let reminders = reminders else { return }

        for reminder in reminders {
            let listName = reminder.calendar.title
                .replacingOccurrences(of: "||", with: "|")
                .replacingOccurrences(of: "\n", with: " ")
            let title = (reminder.title ?? "")
                .replacingOccurrences(of: "||", with: "|")
                .replacingOccurrences(of: "\n", with: " ")
            let id = reminder.calendarItemIdentifier
            print("\(listName)||\(title)||\(id)")
        }
        sema.signal()
    }
    // fetchReminders is async, so signal for the request block
}

sema.wait()  // wait for requestFullAccessToReminders
sema.wait()  // wait for fetchReminders
