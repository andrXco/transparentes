CREATE TABLE `operations` (
	`workspace` text NOT NULL,
	`sequence` integer NOT NULL,
	`request_key` text NOT NULL,
	`fingerprint` text NOT NULL,
	`salt` text,
	`subject` text,
	`unit` text NOT NULL,
	`provider` text,
	`ref` text NOT NULL,
	`snapshot` text NOT NULL,
	`proof` text,
	`status` text NOT NULL,
	`month` text NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX `one_command` ON `operations` (`workspace`,`request_key`);--> statement-breakpoint
CREATE UNIQUE INDEX `write_version` ON `operations` (`workspace`,`sequence`);--> statement-breakpoint
CREATE UNIQUE INDEX `provider_once` ON `operations` (`workspace`,`provider`);--> statement-breakpoint
CREATE UNIQUE INDEX `one_proof` ON `operations` (`proof`);--> statement-breakpoint
CREATE INDEX `lookup_case` ON `operations` (`ref`,`sequence`);